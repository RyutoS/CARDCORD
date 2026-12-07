# Security and privacy

CardCord is an experimental personal project, not a production security boundary. Run it on a trusted host and private LAN/VPN. Do not expose port 8770 or 8771 to the public internet or use public tunnels. Restrict the native listener with your firewall. No service is silently installed.

Never publish `state/`, browser cookies/profiles, `CARDCORD.KEY`, session databases, pairing PINs, personal screenshots or logs. Use dummy fixtures for bug reports. If an old archive containing private data was publicly shared, revoke the affected Discord sessions through official settings, rotate CardCord keys, revoke CardCord web sessions and remove the sensitive material from Git history; deleting the file from a new commit is insufficient.

To reset CardCord access, stop the service, run the following using the project's Python environment, then replace the key on the microSD:

```sh
python -m cardcord reset-access
python -m cardcord key
```

For a custom data directory, include `--data-dir PATH` before each subcommand. These commands do not log out of Discord. Keep physical access to the device and microSD restricted.

Report vulnerabilities privately to Ryuto if an appropriate contact is provided by the repository owner. Do not post exploitable credentials or private conversations in the issue tracker.

Discord prohibits unauthorized automation of personal accounts. CardCord does not offer login bypasses, stealth patches, token extraction, automated bulk sending, scraping campaigns, or guarantees against account restrictions. Use the offline demo when demonstrating the project.
