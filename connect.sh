#!/bin/bash
# Connects your Instagram account. Paste the token when asked: it stays hidden and goes
# straight into GitHub's encrypted secrets. It is not saved on this Mac.
set -euo pipefail
cd "$(dirname "$0")"
api=${IG_API:-https://graph.facebook.com/v27.0}
repo=$(git remote get-url origin | sed -E 's#^.*github\.com[:/]##; s#\.git$##')
# use only this project's GitHub account, and leave the Mac's default account as it is
GH_TOKEN=$(gh auth token --hostname github.com --user "${repo%%/*}"); export GH_TOKEN

printf 'Paste the Instagram token, then press Return (nothing will show): '
read -rs token; echo
token=$(printf %s "$token" | tr -d '[:space:]')
[ -n "$token" ] || { echo "No token pasted."; exit 1; }
case $token in *[!A-Za-z0-9._-]*) echo "That does not look like a token. Copy it again with Meta's copy button."; exit 1;; esac

# the token is handed to curl through a pipe, so it never shows up in the list of running programs
ask() { printf 'url = "%s/%s"\nheader = "Authorization: Bearer %s"\n' "$api" "$1" "$token" | curl -s --max-time 30 -K -; }

names=$(ask "me/assigned_instagram_accounts?fields=id,username&limit=50" | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
except ValueError:
    sys.exit("Could not reach Instagram. Check the internet and try again.")
if "error" in d:
    sys.exit("Instagram did not accept that token: " + d["error"].get("message", "unknown reason"))
print("\n".join(a["username"] for a in d.get("data", [])))')
[ -n "$names" ] || { echo "That token has no Instagram account attached. Generate it again and tick the stories account."; exit 1; }

user=""
for name in $names; do
  read -rp "Should the stories be posted to @$name? (y/n) " ok
  if [ "$ok" = y ]; then user=$name; break; fi
done
[ -n "$user" ] || { echo "Stopped. Nothing was saved."; exit 1; }

expires=$(ask "debug_token?input_token=$token" | python3 -c '
import datetime, json, sys
try:
    d = json.load(sys.stdin)["data"]
except (ValueError, KeyError):
    print("unknown"); sys.exit()
if d.get("scopes") and "instagram_content_publish" not in d["scopes"]:
    sys.exit("This token is not allowed to post: instagram_content_publish is missing. Add it in the configuration and make a new token.")
when = d.get("expires_at")
print("unknown" if when is None else "never" if when == 0 else datetime.datetime.fromtimestamp(when, datetime.timezone.utc).date())')

printf %s "$token" | gh secret set IG_TOKEN -R "$repo"
gh variable set IG_USERNAME -R "$repo" --body "$user"
gh variable set IG_TOKEN_EXPIRES -R "$repo" --body "$expires"
echo "Connected to @$user. The token runs out: $expires."
