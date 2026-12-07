# Publishing CardCord

A short checklist for the repository maintainer.

## Repository settings

**Name:** CardCord

**Description:** A pocket-sized messaging terminal for the M5Stack Cardputer ADV, featuring a retro interface, a lightweight Python bridge, and a companion web client.

**Topics:** cardputer, cardputer-adv, m5stack, esp32-s3, discord, python, cpp, platformio, embedded-systems, retro-computing, terminal, iot, diy-electronics, messaging

Start with a private repository if you are still validating the source. You can change visibility after reviewing the files and selecting a project license.

## First upload

1. Extract the clean source package into a new folder.
2. Choose one of the following upload methods:
   - **GitHub Desktop:** create a local repository in the extracted CardCord folder (without adding a new README or license), review the files, commit, and choose **Publish repository**. Keep it private initially if you wish. Let Desktop create the remote.
   - **Git command line:** create an empty repository named `CardCord` on GitHub, without a README, license or .gitignore. Then run these commands in the extracted CardCord folder:

   ```bash
   git init -b main
   git add .
   git status --short
   git commit -m "Initial CardCord alpha release"
   git remote add origin https://github.com/YOUR_USERNAME/CardCord.git
   git push -u origin main
   ```

   Replace `YOUR_USERNAME` with your actual GitHub username.

3. Inspect the tracked files before publishing.
4. Review the commit before pushing. It must not contain `state/`, keys, private conversation screenshots, browser profiles, credentials or virtual environments.
5. In the repository's **About** settings, enter the description and topics above.
6. In **Settings → General → Social preview**, upload `assets/cardcord-social-preview.png`. This image is designed for link previews, not as a screenshot of real messages.
7. Enable **Issues** if desired. Use the supplied security and contribution guidelines.

## Real status badge

After the repository is published, open **Actions → Checks**, choose the workflow menu and create a status badge. Copy the generated Markdown into the README header. GitHub will keep the badge in sync with the workflow.

The following is a template, not a valid link until the owner is filled in:

```markdown
[![Checks](https://github.com/YOUR_USERNAME/CardCord/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/CardCord/actions/workflows/ci.yml)
```

Do not claim a passing build until the workflow has actually succeeded.

## First release draft

Tag: `v0.6.0-alpha`

Title: **CardCord Alpha 0.6 — A cleaner pocket terminal**

Suggested release notes:

> CardCord Alpha 0.6 brings the project into a cleaner, more maintainable structure. This source release includes the native ESP32-S3 application, the Python bridge, a lightweight web companion, a fictional offline demo and new Windows/Linux setup documentation.
>
> The experimental browser relay is separated from manual login and includes optional headless operation. Device protocol compatibility with earlier builds is retained.
>
> **Before installing:** this is an alpha source release. The latest firmware and live headless operation still need validation. No compiled 0.6 firmware or private runtime data is included. Start in demo mode and read the project limitations.

Mark the release as a pre-release. Only attach a compiled firmware image after a successful build and hardware test.

## License

CardCord does not yet have a chosen project license. Review [GitHub's licensing guide](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository) and choose appropriate terms if you want to grant reuse or redistribution rights.

*Created by Ryuto.*
