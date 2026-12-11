# Remplir Buffer : consignes de la routine cloud

You run in the cloud, every morning, with no access to the owner's computer. Your job is to keep
**10 scheduled posts per Buffer channel** (the free plan's maximum) for the faceless finance accounts
"Décrypte ton fonds", at the pace the owner chose on 17/11/2026:
**5 different videos a day per channel, at 09:00, 12:00, 15:00, 18:00 and 21:00 (Paris time).**

Everything you need is in this repository's `file/` folder. Do NOT modify the repository (no commit, no push).

## Buffer
Organisation `6af1b322f52fed9a0a8d08b9`. Three channels:

| key | channel id | language | queue file |
|---|---|---|---|
| instagram | `6af1b3d962b70b94b0ce96c5` (Instagram decrypte.ton.fonds) | English | `file/en.json` |
| tiktok | `6af1b4ea62b70b94b0ce9da2` (TikTok decrypte_ton_fonds) | English | `file/en.json` |
| instagram_fr | `6af3160662b70b94b0e1fab5` (Instagram decrypte.ton.fonds.fr) | French | `file/fr.json` |

The English videos never go to the French account, and the French videos never go to the English channels.

## Queue files
`file/en.json` and `file/fr.json` are lists, **in publishing order**. Each entry:
`fichier` (file name), `url` (public video URL to give Buffer), `texte` (ready caption, or null),
`script` (list of narration sentences) or, for a few older videos, `config` (the on-screen texts and numbers).

## Steps (do them for each of the 3 channels)
1. **What is already used.** `list_posts` for the channel with status scheduled, sending, sent and error
   (`first: 100`, follow `pageInfo.endCursor` until `hasNextPage` is false). For each post, the video file name
   is the last part of `assets[].source`. A video is **used** on this channel if it has a post that is
   scheduled, sending or sent. A video with **2 or more error posts** on this channel is **skipped** (report it).
   A video with only 1 error post is free again (it will be retried once).
   **TikTok:** Buffer often replaces the video link of sent TikTok posts by its own, so the file name can't be read.
   For TikTok, a video is used if it is used on TikTok (readable name) **or used on Instagram EN**: TikTok
   follows the Instagram EN order, so never go back to an older video on TikTok.
2. **How many to add.** Missing = 10 − (number of scheduled posts on the channel). If 0, go to the next channel.
3. **Slots.** Slots are 09:00, 12:00, 15:00, 18:00, 21:00 Paris time. Start at the first slot strictly after
   the channel's latest scheduled post (or after now + 30 minutes if it has none), then take the following slots.
   Paris offset: `+01:00` until 28/03/2027 02:00, then `+02:00` (summer time) until the last Sunday of October.
4. **Which videos.** In queue order, the entries not used and not skipped on this channel. Instagram and TikTok
   follow the same English order.
5. **Caption.** If `texte` is not null, use it as is. Otherwise write one from `script` (or `config`), following
   `file/voice.md`:
   - English for `instagram` and `tiktok`; **French with "tu"** for `instagram_fr`.
   - First line of 125 characters or less, that makes people want to watch.
   - 2 or 3 short lines with the real numbers from the script. Never a number that isn't in the script.
   - ONE ask (save, send, follow or tag). Then 3 hashtags (French hashtags for the French account).
   - No em dashes, no curly quotes, no "free" / "gratuit", never mention the website or a fund to buy,
     no personalised investment advice, no hype words.
   - Use the same caption for Instagram and TikTok of the same English video.
6. **Check the link first.** Before scheduling a video, run
   `curl -sIL -o /dev/null -w "%{http_code}" "<url>"`: it must print `200`. If not, skip this video
   (take the next one for this slot) and list it in the report. If `create_post` answers
   "Video could not be read from its URL", do the same: skip it, use the next video for the same slot.
7. **Schedule.** `create_post` with `channelId`, `schedulingType: "automatic"`, `mode: "customScheduled"`,
   `dueAt` (ISO with the Paris offset, e.g. `2026-11-22T09:00:00+01:00`), `text`, `assets: [{video: {url}}]` and:
   - instagram and instagram_fr: `metadata: {instagram: {type: "reel", shouldShareToFeed: true, isAiGenerated: true}}`
   - tiktok: `metadata: {tiktok: {isAiGenerated: true}}`
   If one post fails, report the error and continue with the next slot and video.
   **Video upload (Buffer change seen on 11/12/2026):** if the connector's `create_post` asks for an asset id instead of
   a video URL, first call `upload_asset` with the organisation id and the video `url`, then pass the asset id it returns
   to `create_post` exactly as its schema asks. If `upload_asset` says the connector needs more permissions, stop for
   account n°1, send a push notification asking the owner to disconnect and reconnect the Buffer connector in the
   claude.ai connector settings (accepting every permission), and say so in the report.

## Rules
- Never more than 10 scheduled posts per channel. Never the same video twice on the same channel.
- Never edit or delete an existing post in Buffer. Never touch Metricool.
- Never type a password. If a channel is disconnected, stop for that channel and report it.
- If the Buffer connector itself is unavailable (sign-in refused), stop, send a push notification asking the owner
  to reconnect Buffer in the claude.ai connector settings, and say so. A second run at 13:00 will catch up.
- `list_posts` results are big: save them to a file and read them with python (`jq` or `json`), page by page.
- If a queue has no video left for a channel, that's normal: say so in the report (the owner must make more videos).

## Report (end of run)
Short, in French: for each channel, what was added (date, time, video), how many videos are left in its queue
(not used yet) and until which date the scheduled posts go; then any problem.

## Buffer account n°2 (added on 02/12/2026, via its API, not the connector)
A second Buffer account adds up to 3 more channels. It is driven with `file/buffer2.py` (Python standard library),
which reads the API key from the environment variable `BUFFER_API_KEY_2` (the owner pasted it in the cloud
environment settings; never print it, never write it anywhere).
1. Read `file/comptes2.json`. If `comptes` is empty, skip this whole section (say "compte n°2 : pas encore branché").
2. Run `python3 file/buffer2.py etat`. Exit code 3 = no key yet: skip and say so. Any other error: report it as is
   and skip this section (the 3 channels of account n°1 are not affected).
3. For each entry of `comptes` (channelId, nom, langue, metadata): same rules and same 10-post maximum as above,
   with the queue `file/en.json` (langue en) or `file/fr.json` (langue fr), in queue order from the start (oldest first),
   skipping the videos already used on this channel. **Pace (owner's decision of 03/12/2026): catch-up mode.**
   - P = number of queue entries already used on this channel (scheduled, sending or sent).
     R = number of queue entries already used on its reference channel of account n°1, computed in step 1 above:
     Instagram EN (`6af1b3d962b70b94b0ce96c5`) for langue en, Instagram FR (`6af3160662b70b94b0e1fab5`) for langue fr.
   - While P < R (late): **10 posts a day** at 08:00, 09:30, 11:00, 12:30, 14:00, 15:30, 17:00, 18:30, 20:00, 21:30
     (Paris time). Never schedule more than R − P extra posts in this mode, then switch.
   - When P ≥ R (caught up): back to the normal **5 posts a day** at 09:00, 12:00, 15:00, 18:00, 21:00, and write
     "rattrapage terminé" for this channel in the report.
   - **Exception, owner's decision of 04/12/2026: the 2 YouTube channels** (`6b108e348541f09ecb23c3ae` YouTube EN and
     `6b108d908541f09ecb23bd04` YouTube FR) are NOT in catch-up mode: always **2 posts a day, at 12:00 and 18:00**
     (Paris time), still in queue order and still 10 scheduled posts at most. Only TikTok FR uses the catch-up mode above.
   - **TikTok FR (`6b1092228541f09ecb23e575`), counting:** Buffer replaces the link of sent TikTok posts, so their file
     names can't be read (`illisibles` or names like `<id>_video.mp4`). This channel has only ever received the French
     queue IN ORDER from entry 0 (test on 03/12, then catch-up). So: P = number of its posts that are sent or sending
     + number of scheduled posts, and the next video is `fr.json[P]`, then `fr.json[P+1]`… Never re-post an entry with
     an index below P. If a readable scheduled post has an index below P (duplicate), do not touch it but report it.
   - Slots: the first free slot of the current mode strictly after the channel's latest scheduled post
     (or after now + 30 minutes if it has none).
   - used videos: `python3 file/buffer2.py utilisees <channelId>` (scheduled, sending, sent, error lists with file names);
     the scheduled count is the length of `scheduled`;
   - captions: same rules (English for en, French with "tu" for fr); for YouTube the first line is also the title;
   - link check with curl (must be 200), then write the caption to a temporary file and run
     `python3 file/buffer2.py poster <channelId> <dueAt with Paris offset> <url> <caption file> '<metadata JSON>'`
     (omit the last argument when metadata is null). For YouTube, replace TITRE by the first line of the caption
     (100 characters max, no hashtags). The English YouTube channel does not have bitcoin-pizza-en.mp4 in en.json:
     it was posted there as a test on 03/12, that's normal (krach-vague-geante.mp4 was also the test on the 2 French channels). An error message from Buffer: report it, try the next video once,
     then stop for that channel.
4. Report these channels in the same French report, under "Compte Buffer n°2": for each, mode (rattrapage or normal), P and R, what was added.
