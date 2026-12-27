# Pi Store

The list of apps for [Pi Home](https://github.com/RandyNorthrup/pi-home), the home screen for the Raspberry Pi. Everything here is free.

<!-- apps -->
| | App | What it is | Version |
|---|---|---|---|
| <img src="covers/pi-motion-studio.jpg" width="96" alt=""> | [**Motion Studio**](https://github.com/RandyNorthrup/pi-motion-studio) | Visuals that move to your music | 5.0.0 |
| <img src="covers/pi-motion-games.jpg" width="96" alt=""> | [**Motion Games**](https://github.com/RandyNorthrup/pi-motion-games) | Games and worlds for floors and walls | 3.2.0 |
| <img src="covers/pi-camera-wall.jpg" width="96" alt=""> | [**Camera Wall**](https://github.com/RandyNorthrup/pi-camera-wall) | The cameras of a UniFi console | 1.1.0 |
| <img src="covers/pi-home.jpg" width="96" alt=""> | [**Pi Home**](https://github.com/RandyNorthrup/pi-home) | The home screen itself | 1.3.0 |
<!-- end of apps -->

## Getting an app

The Pi Store is a part of Pi Home. There is nothing to install for it.

1. [Install Pi Home](https://github.com/RandyNorthrup/pi-home#installation) on a Raspberry Pi with Raspberry Pi OS Lite.
2. On the display, open the orange bag, **Pi Store**.
3. Pick an app and choose **Get**.

An app that has an update shows it in the store, and *Settings → Apps* updates one or all of them. That is also the place to uninstall an app. What an app remembers stays, unless you choose to delete that too.

## How it works

This repository holds only the list. The code of each app stays in its own repository, and each app has its own versions.

- `apps.json` names the repositories, with a few words about each app. People write this file.
- `catalog.json` is what Pi Home reads: name, version, and the exact commit of each app, how much of it is downloaded, and what it needs from Raspberry Pi OS. So Pi Home can say how much room it takes before somebody gets it. `covers/` has the pictures, and the table above comes from the same place. A script writes all three.

Every two hours an action looks for new releases and writes them into the list, so a new version is in the store soon after its release. An app with a mistake in its new version stays in the list as it was before.

Git gets exactly the commit that the list names, and the name of a commit is also its checksum. So a Raspberry Pi installs what was released, and nobody can change it afterwards without a change in this list.

## Adding an app

The app needs, in a public repository on GitHub:

- a file [`pi-home.json`](https://github.com/RandyNorthrup/pi-home#adding-an-app-of-your-own) with its name, a line about it, a cover and the command that starts it. `packages` names what it needs from Raspberry Pi OS, and `data` where it remembers things: files and folders with the name of the app in theirs. `cache` is optional: folders with things that the app makes or gets again by itself. Pi Home may empty them at any time while the app is not on, so nothing that somebody would miss may be in there.
- a release with a tag such as `v1.0.0`.

Then add an entry to `apps.json`:

```json
{
  "code": "https://github.com/you/your-app",
  "more": "Two or three sentences for the page of the app, at most 400 letters.",
  "needs": "a webcam"
}
```

The next run of the action does the rest. To see it at once:

```bash
pip install -r requirements-dev.txt
python scripts/refresh.py
python -m pytest
```

Apps run with the rights of the user of the Raspberry Pi, so only apps whose code has been looked at come into this list.

## A store of your own

Put `apps.json`, `scripts/` and the workflow into a repository of your own, and tell Pi Home about it with a line in `sudo systemctl edit pi-home`:

```ini
[Service]
Environment=PI_HOME_STORE=https://raw.githubusercontent.com/you/your-store/main/catalog.json
```

The list and the scripts are under the [MIT License](LICENSE). Each app has a license of its own.
