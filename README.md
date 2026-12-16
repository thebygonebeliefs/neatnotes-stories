# NeatNotes stories

Short stories written as NeatNotes notes. Once a day, GitHub posts the next approved one to Instagram as a swipe slideshow.

- `posts/` the slides and caption of each story
- `queue.json` the order. Only stories with `"approved": true` are posted
- `settings.json` the time of day, and the first day to post
- `posted.json` what has been posted, with links
- `.github/workflows/post.yml` the daily timer
- `connect.sh` connects the Instagram account (run again only if the token runs out or stops working)

To test without publishing: Actions → Post next story → Run workflow → `check`.
