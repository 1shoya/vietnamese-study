"""產生越南語固定音檔：讀 texts.json，用 edge-tts 產生女聲(f)與男聲(m) mp3，並寫出 audio/manifest.json。
已存在的檔案會跳過，所以只會補上新加的字。"""
import asyncio, hashlib, json, os, sys, unicodedata
import edge_tts

VOICES = {"f": "vi-VN-HoaiMyNeural", "m": "vi-VN-NamMinhNeural"}
RATE = "-10%"  # 稍微放慢，方便學習
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fname(text):
    t = unicodedata.normalize("NFC", text)
    return hashlib.sha1(t.encode("utf-8")).hexdigest()[:12] + ".mp3"


async def one(sem, text, key, voice, path):
    async with sem:
        for attempt in range(4):
            try:
                await edge_tts.Communicate(text, voice, rate=RATE).save(path)
                if os.path.getsize(path) > 500:
                    return True
            except Exception as e:  # noqa: BLE001
                print(f"retry {attempt} {key} {text!r}: {e}", file=sys.stderr)
            await asyncio.sleep(2 * (attempt + 1))
        if os.path.exists(path):
            os.remove(path)
        return False


async def main():
    texts = json.load(open(os.path.join(ROOT, "texts.json"), encoding="utf-8"))
    sem = asyncio.Semaphore(4)
    manifest, jobs = {k: {} for k in VOICES}, []
    for key, voice in VOICES.items():
        os.makedirs(os.path.join(ROOT, "audio", key), exist_ok=True)
        for text in texts:
            rel = f"{key}/{fname(text)}"
            path = os.path.join(ROOT, "audio", rel)
            manifest[key][text] = rel
            if not os.path.exists(path):
                jobs.append((text, key, voice, path))
    print(f"{len(jobs)} files to generate")
    results = await asyncio.gather(*(one(sem, *j) for j in jobs))
    failed = [j[0] for j, ok in zip(jobs, results) if not ok]
    for key in manifest:
        manifest[key] = {t: r for t, r in manifest[key].items() if os.path.exists(os.path.join(ROOT, "audio", r))}
    with open(os.path.join(ROOT, "audio", "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=0, sort_keys=True)
    print(f"done, {len(failed)} failed: {failed[:10]}")


asyncio.run(main())
