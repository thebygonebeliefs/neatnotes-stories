#!/bin/bash
# Connects your Instagram account. Paste the token when asked: it stays hidden and goes
# straight into GitHub's encrypted secrets. It is not saved on this Mac.
set -euo pipefail
cd "$(dirname "$0")"
repo=$(git remote get-url origin | sed -E 's#^.*github\.com[:/]##; s#\.git$##')
# use only this project's GitHub account, and leave the Mac's default account as it is
GH_TOKEN=$(gh auth token --hostname github.com --user "${repo%%/*}"); export GH_TOKEN
printf 'Paste the Instagram token, then press Return (nothing will show): '
read -rs token; echo
token=$(printf %s "$token" | tr -d '[:space:]')
[ -n "$token" ] || { echo "No token pasted."; exit 1; }
reply=$(printf 'header = "Authorization: Bearer %s"\n' "$token" | curl -s --max-time 30 -K - "https://graph.instagram.com/v27.0/me?fields=user_id,username")
user=$(printf %s "$reply" | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin); d = d["data"][0] if isinstance(d.get("data"), list) else d; print(d["username"])
except Exception:
    pass')
[ -n "$user" ] || { echo "Instagram did not accept that token. Make a new one and try again."; exit 1; }
read -rp "This token is for @$user. Should stories be posted there? (y/n) " ok
[ "$ok" = y ] || { echo "Stopped. Nothing was saved."; exit 1; }
printf %s "$token" | gh secret set IG_TOKEN -R "$repo"
gh variable set IG_USERNAME -R "$repo" --body "$user"
gh variable set IG_TOKEN_DATE -R "$repo" --body "$(date -u +%F)"
echo "Connected to @$user."
