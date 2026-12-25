# Security

- Only the list in the branch `main` counts. Pi Home reads it over HTTPS from GitHub.
- The list names a commit for each app, not a branch or a tag. Git checks that what it gets is that commit.
- Pi Home accepts only repositories on GitHub over HTTPS, and only packages that Raspberry Pi OS itself offers.
- An app runs with the rights of the user of the Raspberry Pi. An entry in this list means that its code has been looked at, not that it is free of mistakes.
- The action that refreshes the list uses only the token that GitHub gives to every action, and may write only to this repository.

Please report a problem through the *Security* tab of this repository rather than in a public issue.
