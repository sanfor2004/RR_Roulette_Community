"""Everything that looks at the screen: the winning number and your chips. It only reads pictures."""
import time

import cv2
import numpy as np

from settings import DIGITS

# The dark diamond above the wheel, as parts of the frame: x, y, width, height
DIAMOND = [906 / 1920, 122 / 1080, 108 / 1920, 108 / 1080]
SAMPLES_PER_SEC = 8   # how often we look at the diamond
STABLE_SAMPLES = 3    # same reading this many times in a row = a result
CLEAR_SECONDS = 2     # number gone this long = ready for the next spin
MATCH = 0.85          # how close a digit must be to a saved one (1.0 = identical)
NOT_A_DIGIT = 0.7     # less like every digit than this = some other shape on the screen, ignored
MARGIN = 0.02         # and how clearly it must beat the second-best digit

# The row of chips at the bottom while you bet: an eye button, then 1k, 5k, 25k, 50k and 100k (1920x1080 pixels)
CHIP_VALUES = (1, 5, 25, 50, 100)                 # in thousands
EYE = (641, 920, 48, 60)                          # x, y, width, height
CHIP_BOXES = [(701 + 118 * i, 920, 106, 60) for i in range(5)]


# ---------- where frames come from ----------
def screen_frames(stop, settings):
    """The live screen. When Windows refuses a picture (locked, or changing resolution) it gives None and tries again."""
    import mss
    while not stop.is_set():
        try:
            with getattr(mss, "MSS", mss.mss)() as grabber:   # new name first, old name for older versions
                while not stop.is_set():
                    began = time.time()
                    screen = min(settings["screen"], len(grabber.monitors) - 1)
                    shot = np.array(grabber.grab(grabber.monitors[screen]))[:, :, :3]
                    yield began, shot
                    time.sleep(max(0, 1 / SAMPLES_PER_SEC - (time.time() - began)))
        except Exception:
            yield time.time(), None
            stop.wait(1)


# ---------- OpenCV: picture -> digits ----------
def crop(frame, box):
    h, w = frame.shape[:2]
    x, y, bw, bh = box
    return frame[round(y * h):round((y + bh) * h), round(x * w):round((x + bw) * w)]


def white_mask(img, brightness=165):
    """Keep only white pixels. The gold wheel is bright too, but it has colour."""
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, (0, 0, brightness), (180, 55, 255))


def shape(mask):
    """One digit as a fixed-size picture, so sizes can be compared."""
    h, w = mask.shape
    small = cv2.resize(mask, (min(48, max(1, round(w * 64 / h))), 64), interpolation=cv2.INTER_AREA)
    out = np.zeros((64, 48), np.uint8)
    x = (48 - small.shape[1]) // 2
    out[:, x:x + small.shape[1]] = small
    return out


def find_digits(img):
    """Digit pictures from the diamond, left to right. Empty if no result is showing."""
    img = cv2.resize(img, (324, 324), interpolation=cv2.INTER_CUBIC)
    yy, xx = np.mgrid[:324, :324]
    inside = (abs(xx - 162) + abs(yy - 162)) < 145
    for brightness in (165, 195, 215):     # stricter each time, to separate touching digits
        mask = white_mask(img, brightness)
        mask[~inside] = 0
        count, labels, info, _ = cv2.connectedComponentsWithStats(mask)
        found = [(info[i][0], i) for i in range(1, count)
                 if 90 < info[i][3] < 150 and info[i][2] < 130 and 110 < info[i][1] + info[i][3] / 2 < 215]
        if all(info[i][2] < 80 for _, i in found):
            break
    if not 1 <= len(found) <= 2:
        return []
    # behind the digits it must be the dark (or coloured) panel, not the bright wheel
    b, g, r = np.median(img[inside & (mask == 0)], axis=0)
    if min(b, g, r) > 110 or np.median([b, g, r]) > 130:
        return []
    out = []
    for _, i in sorted(found):
        x, y, w, h, _ = info[i]
        out.append(shape(np.where(labels[y:y + h, x:x + w] == i, 255, 0).astype(np.uint8)))
    return out


def similarity(a, b):
    a, b = cv2.GaussianBlur(a, (5, 5), 0), cv2.GaussianBlur(b, (5, 5), 0)
    return float(cv2.matchTemplate(a, b, cv2.TM_CCOEFF_NORMED)[0, 0])


class Reader:
    """Compares each digit with the pictures in digits/. File names: <digit>_<anything>.png"""

    def __init__(self):
        DIGITS.mkdir(exist_ok=True)
        load = lambda pattern: [(p.name[0], cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)) for p in sorted(DIGITS.glob(pattern))]
        self.originals = load("*_game.png")
        self.known = [(label, d) for label, d in load("*.png") if self.looks_like(label, d)]

    def looks_like(self, label, d):
        """Is this shape anything like the original picture of that digit? Keeps wrong pictures out."""
        same = [similarity(d, picture) for name, picture in self.originals if name == label]
        return not same or max(same) >= NOT_A_DIGIT

    def are_digits(self, digits):
        """False for lines and other white shapes that aren't digits at all."""
        return not self.originals or all(
            max(similarity(d, picture) for _, picture in self.originals) >= NOT_A_DIGIT for d in digits)

    def read(self, digits):
        text = ""
        for d in digits:
            best = {}
            for label, picture in list(self.known):
                best[label] = max(best.get(label, 0), similarity(d, picture))
            ranked = sorted(((score, label) for label, score in best.items()), reverse=True) + [(0, ""), (0, "")]
            (score, label), (second, _) = ranked[:2]
            if score < MATCH or score - second < MARGIN:
                return None
            text += label
        return int(text) if text and int(text) <= 36 else None

    def learn(self, number, digits):
        if len(str(number)) == len(digits):
            for label, d in zip(str(number), digits):
                if not self.looks_like(label, d):
                    continue
                cv2.imwrite(str(DIGITS / f"{label}_{time.time_ns()}.png"), d)
                self.known.append((label, d))


# ---------- your chips ----------
def upright(picture):
    """The chip counts use the font of the winning number, but upright. This straightens a saved digit."""
    slant = 0.2
    moved = cv2.warpAffine(picture, np.float32([[1, slant, 30], [0, 1, 0]]), (120, 64))
    used = np.where(moved.max(axis=0) > 127)[0]
    return shape(moved[:, used[0]:used[-1] + 1])


class ChipReader:
    """Reads the row of chips. Feed it every frame; it returns the total (in thousands) when that changes."""

    def __init__(self, originals):
        self.known = [(label, upright(picture)) for label, picture in originals]
        self.restart()

    def restart(self):
        """Report the next reading even if it is the same as before."""
        self.last, self.run, self.told = None, 0, None

    def feed(self, frame):
        total = self.read(frame)
        self.run = self.run + 1 if total == self.last else 1
        self.last = total
        if total is None or self.run < STABLE_SAMPLES or total == self.told:
            return None
        self.told = total
        return total

    def read(self, frame):
        """The total, or None if the row isn't showing or a count can't be read."""
        pictures = [crop(frame, (x / 1920, y / 1080, w / 1920, h / 1080)) for x, y, w, h in (EYE, *CHIP_BOXES)]
        lime = [self.is_lime(p) for p in pictures]
        if sum(lime) != 1:                       # exactly one button is always selected while the row shows
            return None
        counts = [self.count(p, on) for p, on in zip(pictures[1:], lime[1:])]
        return None if None in counts else sum(n * value for n, value in zip(counts, CHIP_VALUES))

    @staticmethod
    def is_lime(picture):
        hsv = cv2.cvtColor(picture, cv2.COLOR_BGR2HSV)
        return cv2.inRange(hsv, (28, 180, 170), (45, 255, 255)).mean() > 0.6 * 255

    def count(self, picture, selected):
        """The number beside the chip: black on lime when selected, white on dark otherwise. Faded = no chips."""
        h, w = picture.shape[:2]
        part = picture[round(h * .05):round(h * .95), round(w * .55):round(w * .96)]
        gray = 255 - cv2.cvtColor(part, cv2.COLOR_BGR2GRAY) if selected else part.min(axis=2)
        if not selected and gray.max() < 195:
            return 0
        gray = cv2.resize(gray, (264, 324), interpolation=cv2.INTER_CUBIC)
        mask = cv2.threshold(gray, 0, 255, cv2.THRESH_OTSU)[1]
        n, labels, info, _ = cv2.connectedComponentsWithStats(mask)
        text = ""
        for x, i in sorted((info[i][0], i) for i in range(1, n) if info[i][3] > 60):
            x, y, w, h, _ = info[i]
            digit = shape(np.where(labels[y:y + h, x:x + w] == i, 255, 0).astype(np.uint8))
            ranked = sorted(((similarity(digit, p), label) for label, p in self.known), reverse=True)
            if len(ranked) < 2 or ranked[0][0] < MATCH or ranked[0][0] - ranked[1][0] < MARGIN:
                return None
            text += ranked[0][1]
        return int(text) if text else None


# ---------- spotting a new spin ----------
class SpinDetector:
    """Feed it the diamond picture; it returns (number or None, digits, picture) once per spin."""

    def __init__(self, reader):
        self.reader = reader
        self.last, self.run = None, 0
        self.done = False         # this result is already logged
        self.seen = -1e9          # last time any digits were visible

    def feed(self, t, img):
        digits = find_digits(img)
        if not digits or not self.reader.are_digits(digits):
            self.run = 0
            if t - self.seen > CLEAR_SECONDS:
                self.done = False
            return None
        self.seen = t
        if self.done:
            return None
        reading = (self.reader.read(digits), len(digits))
        self.run = self.run + 1 if reading == self.last else 1
        self.last = reading
        if self.run < STABLE_SAMPLES:
            return None
        self.done = True
        return reading[0], digits, img.copy()
