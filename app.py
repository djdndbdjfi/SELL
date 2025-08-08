import os
import json
import time
import subprocess
import shutil
import asyncio
import aiohttp

# ----------- Configuration -----------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

INPUTS = [
    {
        "name": "SELL",
        "input": os.path.join(BASE_DIR, "output.json"),
        "output": os.path.join(BASE_DIR, "token_ind.json"),
        "failed": os.path.join(BASE_DIR, "failed.json"),
        "cursor": os.path.join(BASE_DIR, "cursor.json"),
        "repo": "nr-codex-like-api2",
        "use_cursor": True
    }
]

GITHUB_TOKEN = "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"
GITHUB_EMAIL = "nabinsingh814148@gmail.com"
GITHUB_USERNAME = "NR-CODEX07"

API_URL = "https://momin-jwt.vercel.app/token?uid={uid}&password={password}"
BATCH_SIZE = 100
MAX_RETRIES = 10
ORIGINAL_DIR = os.getcwd()

# ----------- Token Generator -----------

async def generate_tokens(uid_data):
    tokens = []
    failed = []
    total = len(uid_data)
    start_time = time.time()

    async with aiohttp.ClientSession() as session:
        for index, item in enumerate(uid_data):
            uid = item["uid"]
            password = item["password"]
            success = False

            for attempt in range(1, MAX_RETRIES + 1):
                try:
                    url = API_URL.format(uid=uid, password=password)
                    async with session.get(url, timeout=10) as resp:
                        if resp.status == 200:
                            data = await resp.json()
                            token = data.get("token")
                            if token:
                                elapsed = time.time() - start_time
                                eta = (elapsed / (index + 1)) * (total - index - 1)
                                print(f"[{index + 1}/{total}] ✅ {uid} | Attempt {attempt} | ETA: {int(eta)}s")
                                tokens.append({"token": token})
                                success = True
                                break
                        print(f"[{index + 1}/{total}] ❌ {uid} | Attempt {attempt} | Status: {resp.status}")
                except Exception as e:
                    print(f"[{index + 1}/{total}] ❌ {uid} | Attempt {attempt} | Error: {e}")
                await asyncio.sleep(1)

            if not success:
                failed.append({"uid": uid, "password": password})

    return tokens, failed

# ----------- Cursor Helpers -----------

def get_cursor(cursor_file):
    if cursor_file and os.path.exists(cursor_file):
        try:
            with open(cursor_file, "r") as f:
                return json.load(f).get("index", 0)
        except:
            return 0
    return 0

def update_cursor(cursor_file, new_index):
    if cursor_file:
        with open(cursor_file, "w") as f:
            json.dump({"index": new_index}, f)

# ----------- GitHub Uploader -----------

def upload_to_github(repo_name, output_file):
    clone_dir = os.path.expanduser(f"~/{repo_name}")
    if os.path.exists(clone_dir):
        shutil.rmtree(clone_dir)

    print(f"📥 Cloning GitHub repo {repo_name}...")
    git_url = f"https://{GITHUB_TOKEN}@github.com/{GITHUB_USERNAME}/{repo_name}.git"
    subprocess.run(["git", "clone", git_url, clone_dir], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if not os.path.isdir(clone_dir):
        print(f"❌ GitHub clone failed for {repo_name}.")
        return

    try:
        file_name = os.path.basename(output_file)
        dest_path = os.path.join(clone_dir, file_name)
        shutil.copy(output_file, dest_path)

        os.chdir(clone_dir)
        subprocess.run(["git", "config", "user.email", GITHUB_EMAIL])
        subprocess.run(["git", "config", "user.name", GITHUB_USERNAME])
        subprocess.run(["git", "add", file_name])
        subprocess.run(["git", "commit", "-m", f"🔁 Updated {file_name}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["git", "push", "origin", "main"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(f"✅ Uploaded {file_name} to GitHub repo {repo_name}.")
    except Exception as e:
        print(f"❌ GitHub upload failed for {repo_name}: {e}")
    finally:
        os.chdir(ORIGINAL_DIR)

# ----------- Main Loop -----------

while True:
    print("🔁 Starting new cycle...\n")

    for job in INPUTS:
        print(f"📂 Processing source: {job['name']}")

        if not os.path.exists(job["input"]):
            print(f"❌ File not found: {job['input']}")
            continue

        try:
            with open(job["input"], "r") as f:
                all_uids = json.load(f)
        except json.JSONDecodeError:
            print(f"❌ Invalid JSON in {job['input']}")
            continue

        if job["use_cursor"]:
            cursor = get_cursor(job["cursor"])
            next_cursor = cursor + BATCH_SIZE
            uid_batch = all_uids[cursor:next_cursor]

            if not uid_batch:
                print(f"✅ All batches processed for {job['name']}. Resetting cursor.\n")
                update_cursor(job["cursor"], 0)
                continue
        else:
            uid_batch = all_uids
            print(f"⚡ {job['name']} source: Processing all {len(uid_batch)} accounts")

        print(f"⚡ Generating tokens with retries for {job['name']}")
        try:
            tokens, failed = asyncio.run(generate_tokens(uid_batch))
        except Exception as e:
            print(f"❌ Token generation failed: {e}")
            continue

        try:
            with open(job["output"], "w") as f:
                json.dump(tokens, f, indent=2)
            with open(job["failed"], "w") as f:
                json.dump(failed, f, indent=2)
            print(f"✅ Saved {len(tokens)} tokens | ❌ Failed: {len(failed)}\n")
        except Exception as e:
            print(f"❌ Failed to write output files: {e}")
            continue

        if job["repo"] == "nr-codex-like-api2":
            upload_to_github(job["repo"], job["output"])

        if job["use_cursor"]:
            update_cursor(job["cursor"], next_cursor)

    print("⏳ Waiting 6 hours for next cycle...\n")
    time.sleep(21,600)