"""YouTube Data API v3: OAuth client, reference-channel research, upload, thumbnail."""
import time

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

import config

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]


def client():
    if not (config.YT_CLIENT_ID and config.YT_CLIENT_SECRET and config.YT_REFRESH_TOKEN):
        return None
    creds = Credentials(
        token=None,
        refresh_token=config.YT_REFRESH_TOKEN,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=config.YT_CLIENT_ID,
        client_secret=config.YT_CLIENT_SECRET,
        scopes=SCOPES,
    )
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def reference_titles(yt, handle, max_items=50):
    """Titles of the reference channel's latest uploads -> used only as *topic inspiration*."""
    try:
        ch = yt.channels().list(part="contentDetails", forHandle=handle.lstrip("@")).execute()
        if not ch.get("items"):
            return []
        uploads = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        res = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=max_items).execute()
        return [i["snippet"]["title"] for i in res.get("items", [])]
    except HttpError as e:
        print("Could not read reference channel:", e)
        return []


def upload(yt, video_path, title, description, tags, privacy, category_id, language):
    body = {
        "snippet": {
            "title": title[:100],
            "description": description[:4900],
            "tags": tags[:30],
            "categoryId": category_id,
            "defaultLanguage": language,
            "defaultAudioLanguage": language,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "embeddable": True,
        },
    }
    media = MediaFileUpload(str(video_path), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    response, retries = None, 0
    while response is None:
        try:
            status, response = req.next_chunk()
            if status:
                print(f"  upload {int(status.progress() * 100)}%")
        except HttpError as e:
            if e.resp.status in (500, 502, 503, 504) and retries < 6:
                retries += 1
                time.sleep(2 ** retries)
                continue
            raise
    return response["id"]


def set_thumbnail(yt, video_id, path):
    try:
        yt.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(str(path), mimetype="image/jpeg")).execute()
        print("  thumbnail set")
    except HttpError as e:
        # Custom thumbnails need a phone-verified channel.
        print("  thumbnail not set (verify your channel at youtube.com/verify):", e)
