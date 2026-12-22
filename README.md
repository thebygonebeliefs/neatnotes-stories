# NeatNotes stories

Short stories written as NeatNotes notes. Every two days, GitHub posts the next approved one to Instagram as a swipe slideshow.

- `posts/` the slides and caption of each story
- `queue.json` the order. Only stories with `"approved": true` are posted. `"from": "2026-12-25"` holds a story until that day
- `settings.json` the time of day, the first day to post, and the days between posts
- `posted.json` what has been posted, with links
- `.github/workflows/post.yml` the daily timer
- `connect.sh` connects the Instagram account (run again only if the token runs out or stops working)

To test without publishing: Actions → Post next story → Run workflow → `check`.
