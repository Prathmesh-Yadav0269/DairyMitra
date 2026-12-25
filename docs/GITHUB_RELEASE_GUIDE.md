# DairyMitra — GitHub Release Guide

**Target Repository:** `https://github.com/Prathmesh-Yadav0269/DairyMitra`  
**Default Branch:** `main`  
**Preserved Verified Release Branch:** `release/v2.0-verified`  
**Preserved Upstream Reference:** `origin` (`https://github.com/Sakshii0204/Dairymitra.git`) — never pushed to.

## Release & License Status
- Root [LICENSE](../LICENSE) added using conservative **All Rights Reserved — No Additional Permission Granted** terms, preserving Sakshi Pawar's original attribution and third-party dependency licenses without inventing an open-source grant or IP transfer.
- Both `main` (default branch) and `release/v2.0-verified` are pushed cleanly without force-pushing or deleting release history.
- Zero hardcoded local Windows paths across public Markdown documentation; zero real secrets in working tree or Git history.

## Fresh Clone & Reproducible Setup Verification
```powershell
git clone https://github.com/Prathmesh-Yadav0269/DairyMitra.git
cd DairyMitra
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-lock.txt
Copy-Item .env.example .env
# Edit .env: set APP_SECRET_KEY (>=32 chars), MONGODB_URI, optional GEMINI_API_KEY
python -m pytest -q
streamlit run app.py
```
