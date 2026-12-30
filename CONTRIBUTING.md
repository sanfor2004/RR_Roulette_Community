# Contributing

Thanks for helping. Bug reports, ideas, translations and code are all welcome.

## Report a problem or an idea

[Open an issue](https://github.com/sanfor2004/RR_Roulette_Community/issues/new/choose) and pick a form. Search the open issues first: someone may have written the same thing.

## Change the code

1. Fork the repo and make a branch.
2. Install what the app needs: `python -m pip install -r requirements.txt`
3. Make your change. The [README](README.md#change-something) says where options, methods and languages live.
4. Open the app with `start.bat` and try your change. If it touches the reading of the screen, try it with the real game.
5. Open a pull request and say what changed and how you tried it.

Keep one change in each pull request. Small ones are easier to check.

## Fix or add a language

Edit the right side of each line in `languages/<code>.json`, and keep the parts in `{braces}` as they are.

## What won't be accepted

- Anything that clicks, types, or reads or changes the game's memory or files
- Anything that hides the app from the game's anti-cheat
- Text that promises wins. The app is honest: roulette is luck.

By sending code, you agree that it is shared under the [MIT license](LICENSE).
