# NeatNotes stories

Short stories written as NeatNotes notes. Once a day, GitHub posts the next approved one to Instagram as a swipe slideshow.

- `posts/` the slides and caption of each story
- `queue.json` the order. Only stories with `"approved": true` are posted
- `posted.json` what has been posted, with links
- `.github/workflows/post.yml` the daily timer
- `connect.sh` connects the Instagram account (run again about every 50 days, when the connection is about to run out)

To test without publishing: Actions → Post next story → Run workflow → `check`.
