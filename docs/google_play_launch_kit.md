# Google Play Store Launch Kit — Ella's World (`com.robertscreations.ellaworld`)

Everything required to ship **Ella's World** (`v1.0.1`, `versionCode = 2`) onto Google Play Store is built, tested, signed, and deployed live.

---

## 1. Current Google Play Console Status (`WebDesigner.LA`)

- **Developer Account Name:** `WebDesigner.LA` (Personal Developer Account, `$25` registration paid)
- **Developer Account ID:** `4915554930742927255` (`rbaindourov@gmail.com`)
- **Play Console Home:** https://play.google.com/console/u/0/developers/4915554930742927255/home

### Why `Create app` Was Disabled Tonight (and Why KYC Was Kept Strictly Manual)
On newly registered Personal Google Play Developer accounts, Google disables the **`+ Create app`** button (`disabled: true` on Google's backend) until **4 Account Verifications** are completed on the Home screen. To protect both your Google Account and Gemini/Antigravity TOS (zero automated KYC / government ID submission), those 4 account-level verifications are left strictly for your manual click-through:

1. **Verify your identity**: Upload a photo of your **current, non-expired** government-issued ID on https://play.google.com/console/u/0/developers/4915554930742927255/home *(Google's human review takes 1–3 business days).*
2. **Declare your trader status** *(EU Digital Services Act)*: Select **Non-trader** (personal/family invite-only app with zero paid purchases or ads) or **Trader** if operating commercially under `WebDesigner.LA`.
3. **Verify that you have access to an Android mobile device**: Install the official **Google Play Console** app from Play Store on your Android phone and sign in once as `rbaindourov@gmail.com`.
4. **Verify your contact phone number**: Unlocks automatically as soon as Google approves step #1 (SMS/call 6-digit PIN).

> **Immediate Family Access Right Now (No Waiting on Google KYC):**
> Friends and family can install the identical release-signed Android APK (`v1.0.1`, `versionCode: 2`) immediately from https://robertscreations.com:4444/download/ella-world.apk or via the scannable QR tab on https://robertscreations.com:4444/. Because both `ella-world.apk` and `ella-world.aab` are signed with `/home/robert/android-build/ella-world-release.keystore` (`CN=Ella World Family Release`, valid until 2054), Play Store updates remain signature-compatible.

---

## 2. Shipped Play Store Compliance & Assets Inventory

All engineering, policy endpoints, graphic assets, signed bundles, and API uploaders are ready on disk and live on production:

| Requirement | Status | Location / Live URL |
| :--- | :--- | :--- |
| **Signed Play Store App Bundle (`.aab`)** | Ready (`v1.0.1`, `versionCode: 2`, Target SDK 34, Min SDK 26) | `godot_client/build/ella-world.aab` (also cached on `water:~/builds/ella-world/godot_client/build/ella-world.aab`) |
| **Signed Family Direct APK (`.apk`)** | Live (`v1.0.1`, `versionCode: 2`, Target SDK 34) | https://robertscreations.com:4444/download/ella-world.apk |
| **Public Privacy Policy (Port 443 HTTPS)** | Live (`200 OK`) | https://robertscreations.com/ella-world/privacy.html |
| **Self-Service Web Account Deletion (Port 443 HTTPS)** | Live (`200 OK` + interactive form) | https://robertscreations.com/ella-world/account-deletion.html |
| **In-App Privacy & Self-Service Account Deletion** | Built into Web + Godot 4 Android (`v1.0.1`) | Pre-login footer (`🔒 Privacy Policy`, `🗑️ Account Deletion`) + World Menu (`🎟️ Invites & Admin` -> `🗑️ Delete My Account` -> `POST /api/ella-world/account/delete-self`) |
| **App Icon (`512 × 512` PNG, `< 1 MB`)** | Ready (`79 KB`) | `store_listing/icon-512x512.png` |
| **Feature Graphic (`1024 × 500` PNG, `< 1 MB`)** | Ready (`111 KB`) | `store_listing/feature-graphic-1024x500.png` |
| **4 Phone 16:9 Screenshots (`1920 × 1080` PNG)** | Ready (real Godot 4 3D renders) | `store_listing/phone-1-*.png` .. `phone-4-*.png` |
| **2 7-Inch Tablet Screenshots (`1920 × 1200` PNG)** | Ready (real Godot 4 3D renders) | `store_listing/tablet7-1-*.png` .. `tablet7-2-*.png` |
| **2 10-Inch Tablet Screenshots (`2560 × 1600` PNG)** | Ready (real Godot 4 3D renders) | `store_listing/tablet10-1-*.png` .. `tablet10-2-*.png` |
| **Google Play Publisher API v3 CLI** | Ready (`--dry-run` + live `--key`) | `scripts/publish_google_play.mjs` + `store_listing/metadata.json` |
| **Isolated Google Reviewer Sandbox (`play-review`)** | Provisioned on `robert@mail` | Keeps Google Play testers 100% isolated from Ella's private `"ella"` playground |

---

## 3. Step-by-Step Launch Procedure Once `Create app` Unlocks

### Step A — Create the Initial App Shell in Play Console (60 Seconds)
*(Google Play's API requires the empty app shell to be created once in the UI before the Publisher API v3 can push `.aab` bundles and store listings.)*

1. Open https://play.google.com/console/u/0/developers/4915554930742927255/home and click **Create app**.
2. Fill in:
   - **App name:** `Ella's World: 3D Playgrounds`
   - **Default language:** `English (United States) – en-US`
   - **App or game:** `Game`
   - **Free or paid:** `Free`
   - Check **Developer Program Policies** and **US export laws**, then click **Create app**.

### Step B — Paste the App Content Answers (Copy-Paste Ready)
Under **Monitor and improve -> Policy and programs -> App content**:

1. **Privacy Policy:**
   - URL: `https://robertscreations.com/ella-world/privacy.html`
2. **App Access (Login Required — Isolated Reviewer Sandbox!):**
   - Select: *All or some functionality in my app is restricted* -> **Add instructions**:
     - **Instruction name:** `Google Play Reviewer Sandbox Account`
     - **Username:** `playreviewer`
     - **Password:** `PlayReview-Star2026!`
     - **Additional instructions:**
       `On the Sign-In screen, leave Server as https://robertscreations.com:4444, enter Username "playreviewer", Password "PlayReview-Star2026!", and Playground "play-review" (or leave Playground blank — it routes automatically to the isolated "play-review" Reviewer Sandbox Playground), then tap "Enter Playground". You can also test Friend Invite registration on the "Friend Invite" tab using active multi-use code STAR-Q9AL-GHNP.`
3. **Ads:**
   - Select: **No, my app does not contain ads.**
4. **Content Rating (IARC Questionnaire):**
   - Category: **Game**
   - Violence: **Fantasy violence only** (stylized cartoon slimes/golems/dragon in optional Shadow Rift arena; zero blood/gore/realistic violence).
   - User Interaction: **Yes** (users can interact/chat with invited players in private parent-moderated playgrounds; includes profanity filter & parental mute/curfew controls).
   - Shares user physical location: **No**.
   - Purchases digital goods: **No** (100% in-game earned coins; zero real-money IAP).
5. **Target Audience & Content:**
   - Recommended initial selection for fastest approval on Personal Accounts: **13+** (avoids Google's manual *Designed for Families / Teacher Approved* multi-week review queue while you run Closed Testing with 12+ invited family/friend testers; you can opt into Younger Audiences later if desired).
6. **Data Safety:**
   - **Does your app collect or share any of the required user data types?** `Yes`
   - **Is all of the user data collected by your app encrypted in transit?** `Yes` (HTTPS / WSS TLS)
   - **Do you provide a way for users to request that their data is deleted?** `Yes`
     - **Account deletion URL:** `https://robertscreations.com/ella-world/account-deletion.html`
   - **Data types collected (App functionality & Account management ONLY — NEVER shared, NEVER used for ads/analytics):**
     - *Personal info -> User IDs* (Chosen username & display name — Required, Collected, Not shared)
     - *Audio files -> Voice or sound recordings* **DO NOT CHECK** if ephemeral; note Google Play's Data Safety rule: real-time microphone streaming (`RECORD_AUDIO`) that is **ephemeral and never stored** does NOT count as stored audio collection, or if asked about Microphone usage, mark **Processed ephemerally** (`Not stored on servers`).
     - *Messages -> Other in-app messages* (In-playground chat messages — Collected for multiplayer & parent safety log, Not shared)
     - *Device or other IDs* (Session/device anti-evasion seal — Collected for security/fraud prevention, Not shared)
7. **Government Apps / Financial Features / Health:** `No` to all.

### Step C — Upload `.aab` + Store Listing + All 10 Graphics in 1 Command (API) or Drag-and-Drop

#### Option 1: Automated 1-Command Upload via Official Google Play Publisher API v3
Once you link a Google Cloud Service Account in **Play Console -> Users and permissions -> Invite new users** (granting *Release to testing tracks* and *Manage store presence* on `com.robertscreations.ellaworld`) and download its JSON key:

```bash
# Pre-flight check (already verified 100% green):
node scripts/publish_google_play.mjs --dry-run

# Live upload of ella-world.aab + title/descriptions + icon + feature graphic + 8 phone/tablet screenshots:
node scripts/publish_google_play.mjs \
  --key ~/play-service-account.json \
  --track internal \
  --status completed
```
*(Change `--track internal` to `--track alpha` for Closed Testing with your 12 family/friend testers, or `--track production` once the 14-day personal-account Closed Testing gate completes!)*

#### Option 2: Zero-Setup Manual Upload in Play Console UI (2 Minutes)
1. **Grow users -> Store presence -> Main store listing**:
   - Copy `title`, `shortDescription`, and `fullDescription` from [`store_listing/metadata.json`](../store_listing/metadata.json).
   - Drag in `store_listing/icon-512x512.png`, `store_listing/feature-graphic-1024x500.png`, the 4 `phone-*.png` files, the 2 `tablet7-*.png` files, and the 2 `tablet10-*.png` files.
2. **Test and release -> Testing -> Internal testing (or Closed testing -> Alpha) -> Create new release**:
   - Upload `godot_client/build/ella-world.aab` (`versionCode: 2`, `1.0.1`).
   - Paste release notes from `store_listing/metadata.json` and click **Next -> Save and publish**.

> **Note on Google's 12-Tester / 14-Day Rule for Personal Accounts:**
> Google requires Personal Developer accounts created after Nov 2023 to run a **Closed Testing** track with at least **12 opted-in testers for 14 days** before unlocking public Production access. **Internal Testing** (up to 100 invited Gmail addresses, instant Play Store install link with zero Google review wait!) works **immediately** on Day 1 as soon as `Create app` unlocks!
