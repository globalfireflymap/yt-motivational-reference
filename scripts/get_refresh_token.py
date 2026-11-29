"""Run ONCE on your own computer to authorize the bot to upload to your channel.

1. Put the OAuth client file downloaded from Google Cloud (Desktop app) next to this
   script as client_secret.json
2. pip install google-auth-oauthlib
3. python scripts/get_refresh_token.py
4. Log in with the Google account that owns @betterdaybyday0 and pick that channel.
5. Copy the 3 printed values into GitHub > Settings > Secrets and variables > Actions.
"""
import json
from pathlib import Path

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]

secret_file = Path(__file__).with_name("client_secret.json")
flow = InstalledAppFlow.from_client_secrets_file(str(secret_file), SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
info = json.loads(secret_file.read_text())
info = info.get("installed") or info.get("web")

print("\nAdd these as GitHub repository secrets:\n")
print("YT_CLIENT_ID     =", info["client_id"])
print("YT_CLIENT_SECRET =", info["client_secret"])
print("YT_REFRESH_TOKEN =", creds.refresh_token)
