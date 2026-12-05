# Genshin Data Collector (HoYoLAB → GOOD v2 JSON)

Exports all of your owned **Genshin Impact** characters and their currently equipped gear (weapons, refinements, talents, constellations, and artifacts with substats) from the **HoYoLAB Battle Chronicle API** into a **GOOD v2** JSON file compatible with [Genshin Optimizer](https://frzyc.github.io/genshin-optimizer/) and other community tools.

Works for players on **Android**, iOS, PC, and PlayStation—no screen scraping or OCR required.

- **Python compatibility:** Python 3.10+

---

## 1. Setup

Create/activate the virtual environment and install dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## 2. Get Your HoYoLAB Cookies

1. Open [https://www.hoyolab.com](https://www.hoyolab.com) in your desktop browser and log in.
2. Open your **Genshin Impact Battle Chronicle** at least once to make sure your profile is active.
3. Open DevTools (`F12`) → **Application** tab (Chrome/Edge) or **Storage** tab (Firefox) → **Cookies** → `https://www.hoyolab.com`.
4. Copy the values of:
   - `ltuid_v2`
   - `ltoken_v2`
   - `ltmid_v2` *(optional, include it if present)*
5. Copy `.env.example` to `.env` and paste your values:

```powershell
Copy-Item .env.example .env
```

> **Security note:** Never share your `.env` file or cookies with anyone. `.env` is already listed in `.gitignore`.

---

## 3. Run the Exporter

Export your roster and equipped gear to `genshin_good.json`:

```powershell
.\.venv\Scripts\python.exe collect_genshin_data.py
```

### Useful Options

- **Specify your UID explicitly** (otherwise auto-detected from HoYoLAB):
  ```powershell
  .\.venv\Scripts\python.exe collect_genshin_data.py --uid 700000000
  ```
- **Also save full computed character & weapon stats** (Total HP, ATK, DEF, Crit, EM, ER, weapon main/sub stats, and artifact roll counts—which aren't part of the minimal GOOD schema):
  ```powershell
  .\.venv\Scripts\python.exe collect_genshin_data.py --output genshin_good.json --detailed-output genshin_detailed.json
  ```

---

## 4. Import into Genshin Optimizer

1. Open [Genshin Optimizer](https://frzyc.github.io/genshin-optimizer/).
2. Go to **Setting** (Database) → **Upload / Paste GOOD JSON**.
3. Select `genshin_good.json`.

---

## Running Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
