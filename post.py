#!/usr/bin/env python3
"""Posts the next approved story to Instagram as a swipe slideshow. Run by .github/workflows/post.yml.

    python3 post.py check    sign in, upload every waiting story to Instagram, but publish nothing
    python3 post.py post     the daily run: publish at the time in settings.json, with the gap between posts that settings.json asks for
    python3 post.py now      publish the next approved story straight away

Needs IG_TOKEN (secret) and IG_USERNAME (the only account it may post to).
queue.json decides the order; a story is only posted when "approved" is true, and not before its "from" date if it has one.
"""
import datetime, json, os, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
API = os.environ.get("IG_API", "https://graph.facebook.com/v27.0")
TOKEN = os.environ.get("IG_TOKEN", "").strip()
WAIT = float(os.environ.get("IG_WAIT", "5"))


class ApiError(Exception):
    pass


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def due_today():
    """When today's story should go out, or None if there is nothing to do in this run."""
    s = json.loads((HERE / "settings.json").read_text())
    here = now().astimezone(ZoneInfo(s["timezone"]))
    if here.date() < datetime.date.fromisoformat(s["first_day"]):
        print(f"::notice::Posting starts on {s['first_day']}. Nothing was posted.")
        return None
    for p in json.loads((HERE / "posted.json").read_text()):
        when = datetime.datetime.strptime(p["when"], "%Y-%m-%dT%H:%M:%S%z")
        last = when.astimezone(here.tzinfo).date()
        if last == here.date():
            print(f"::notice::Today's story is already out ({p['slug']}).")
            return None
        free = last + datetime.timedelta(days=s.get("days_between_posts", 1))
        if here.date() < free:
            print(f"::notice::{p['slug']} went out on {last}, so the next story waits until {free}. Nothing was posted.")
            return None
    hour, minute = map(int, s["post_time"].split(":"))
    due = here.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if due - here > datetime.timedelta(minutes=80):
        print(f"::notice::Too early: the next story goes out at {s['post_time']}. Nothing was posted.")
        return None
    return due


def call(method, path, tries=3, **params):
    data = urllib.parse.urlencode(params)
    url = f"{API}/{path}" + (f"?{data}" if method == "GET" and data else "")
    for left in range(tries - 1, -1, -1):
        req = urllib.request.Request(url, method=method, data=data.encode() if method == "POST" else None,
                                     headers={"Authorization": f"Bearer {TOKEN}"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            try:
                msg = json.loads(body)["error"]
                msg = msg.get("error_user_msg") or msg.get("message") or body
            except (ValueError, KeyError, AttributeError):
                msg = body[:300]
            if e.code < 500 or not left:
                raise ApiError(f"Instagram said ({e.code}): {msg}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            if not left:
                raise ApiError(f"could not reach Instagram: {e}") from None
        time.sleep(WAIT)


def same(a, b):
    return " ".join((a or "").split()) == " ".join((b or "").split())


def find_post(user, caption):
    """The account's own recent post with this caption, if there is one."""
    for m in call("GET", f"{user}/media", fields="id,caption,permalink,timestamp", limit=50).get("data", []):
        if same(m.get("caption"), caption):
            return m


def wait_ready(container):
    for _ in range(40):
        status = call("GET", container, fields="status_code").get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise ApiError(f"Instagram could not process an upload ({status})")
        time.sleep(WAIT)
    raise ApiError("Instagram took too long to process the slides")


def remember(slug, media):
    path = HERE / "posted.json"
    log = json.loads(path.read_text())
    log.append({"slug": slug, "id": media.get("id"), "link": media.get("permalink"),
                "when": media.get("timestamp") or datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")})
    path.write_text(json.dumps(log, indent=2) + "\n")


def main(mode):
    if mode not in ("check", "post", "now"):
        sys.exit(__doc__)
    if not TOKEN:
        print("::notice::Instagram is not connected yet (run connect.sh). Nothing was posted.")
        return
    due = due_today() if mode == "post" else None
    if mode == "post" and not due:
        return
    accounts = call("GET", "me/assigned_instagram_accounts", fields="id,username", limit=50).get("data", [])
    expected = os.environ.get("IG_USERNAME", "").strip().lstrip("@").lower()
    me = next((a for a in accounts if expected and a["username"].lower() == expected), None)
    if not me:
        found = ", ".join("@" + a["username"] for a in accounts) or "no account"
        sys.exit(f"The token is for {found}, but this is set up for @{expected or '(nobody)'}. Nothing was posted.")
    user = me["id"]
    print(f"Signed in as @{me['username']}")

    done = {p["slug"] for p in json.loads((HERE / "posted.json").read_text())}
    todo = [q for q in json.loads((HERE / "queue.json").read_text()) if q.get("approved") is True and q["slug"] not in done]
    if mode == "check":
        for q in todo:
            send(user, q["slug"], mode, None)
            print(f"{q['slug']} goes out on {q['from']} or later" if q.get("from") else f"{q['slug']} goes out in its turn")
    else:
        today = now().astimezone(ZoneInfo(json.loads((HERE / "settings.json").read_text())["timezone"])).date()
        ready = [q for q in todo if not q.get("from") or datetime.date.fromisoformat(q["from"]) <= today]
        if ready:
            return send(user, ready[0]["slug"], mode, due)
        if todo:
            print(f"::notice::The next story, {todo[0]['slug']}, waits until {todo[0]['from']}. Nothing was posted.")
    if not todo:
        print("::notice::No approved stories are waiting. Nothing was posted.")


def send(user, slug, mode, due):
    caption = (HERE / "posts" / slug / "caption.txt").read_text(encoding="utf-8").strip()
    slides = sorted((HERE / "posts" / slug).glob("slide_*.jpg"))
    if not 2 <= len(slides) <= 20:
        sys.exit(f"{slug} has {len(slides)} slides; Instagram allows 2 to 20")
    print(f"Next story: {slug} ({len(slides)} slides)")

    already = find_post(user, caption)
    if already:                                  # published earlier, but that run could not save its note
        print(f"::notice::{slug} is already on Instagram: {already.get('permalink')}. Not posting it twice.")
        if mode != "check":
            remember(slug, already)
        return

    base = os.environ["IMAGE_BASE"].rstrip("/")
    children = []
    for s in slides:
        children.append(call("POST", f"{user}/media", image_url=f"{base}/posts/{slug}/{s.name}", is_carousel_item="true")["id"])
    for c in children:
        wait_ready(c)
    post = call("POST", f"{user}/media", media_type="CAROUSEL", children=",".join(children), caption=caption)["id"]
    wait_ready(post)
    print("Instagram accepted all the slides and the caption")
    if mode == "check":
        print(f"::notice::Check passed: {slug} is ready. Nothing was posted.")
        return

    if due and due > now():                      # GitHub's timer is started early because it often runs late
        print(f"Everything is ready. Waiting until {due:%H:%M}", flush=True)
        time.sleep((due - now()).total_seconds())
    try:
        media = call("POST", f"{user}/media_publish", tries=1, creation_id=post)   # never retried: it could post twice
        try:
            media = call("GET", media["id"], fields="id,permalink,timestamp")
        except ApiError:
            pass                                 # it is posted, only the link is missing
    except ApiError as e:
        time.sleep(WAIT)
        media = find_post(user, caption)         # an error can come back even though the post went up
        if not media:
            raise e
    remember(slug, media)
    print(f"::notice::Posted {slug}: {media.get('permalink')}")


def token_reminder():
    day = os.environ.get("IG_TOKEN_EXPIRES", "").strip()        # a date, or "never"
    if TOKEN and day[:1].isdigit():
        left = (datetime.date.fromisoformat(day) - datetime.date.today()).days
        if left <= 10:
            sys.exit(f"The Instagram connection runs out in {max(left, 0)} days. Make a new token and run connect.sh again.")


if __name__ == "__main__":
    try:
        main(sys.argv[1] if len(sys.argv) > 1 else "")
    except ApiError as e:
        sys.exit(f"{e}. Nothing more was done.")
    token_reminder()
