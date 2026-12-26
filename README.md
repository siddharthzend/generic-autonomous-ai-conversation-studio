# Generic Autonomous AI Conversation Studio

Maintained by **Siddharth Mishra**.

A local Streamlit application for creating and observing autonomous conversations between two independently configured AI agents.

## Requirements

- Python 3.11 or newer
- A Google Gemini API key
- Optional local TTS support from `pyttsx3`

## Setup

```powershell
cd D:\agents-talking
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `GOOGLE_API_KEY` in `.env`. Configure optional `DAILY_BUDGET_USD`, `SESSION_BUDGET_USD`, `MAX_OUTPUT_TOKENS`, and `MAX_CONTEXT_MESSAGES`.

## Run

```powershell
streamlit run app.py
```

Open the local URL printed by Streamlit.

Add `#1` to the URL to open Topic Discussion directly, or `#2` to open
Discussion over Document, for example `http://localhost:8501/#2`.

## Usage limits

- `DAILY_BUDGET_USD`: estimated Gemini spend per day across all users
- `SESSION_BUDGET_USD`: estimated spend for one discussion
- `MAX_DISCUSSIONS_PER_USER`: discussions per IP address per day (default 10)

Days reset at 00:00 UTC. The figures are estimates, so also set a budget alert
in your Google billing account.

## Default Model IDs

- Agent A default: `gemini-3.1-flash-lite`
- Agent B default: `gemini-3.8-flash`

The model IDs are registry entries and are not silently replaced. Verify provider access and pricing before production use.

## Tests

```powershell
pytest -q
```

## Notes

- API credentials remain in environment variables and are never displayed in the frontend.
- SQLite history is stored in `data/conversations.db`.
- The conversation loop has no fixed topic sequence or response scripts.
- START, PAUSE, RESUME, STOP, and NEW CONVERSATION control the local session.
- Stop can cancel a pending generation task where the SDK and event loop permit it.

## AWS EC2 deployment

The repository includes a Docker image and a GitHub Actions deployment workflow for an EC2 Ubuntu host.

1. Launch an Ubuntu EC2 instance in the selected region.
2. Allow inbound TCP ports `22` and `80` in the instance security group.
3. Upload the instance SSH private key to GitHub.
4. Run `deploy/ec2-bootstrap.sh` once on the instance:

```bash
bash deploy/ec2-bootstrap.sh
```

5. In GitHub, open **Settings > Secrets and variables > Actions** and add:

- `EC2_HOST`: EC2 public DNS name or Elastic IP
- `EC2_USER`: typically `ubuntu`
- `EC2_SSH_KEY`: PEM private key contents
- `EC2_APP_DIR`: optional, defaults to `$HOME/agents-talking`
- `EC2_REPOSITORY`: optional repository clone URL
- `GOOGLE_API_KEY`: Gemini API key
- `DAILY_BUDGET_USD`: optional, for example `10`
- `SESSION_BUDGET_USD`: optional, for example `2`

6. Push to `main` or run **Deploy to AWS EC2** manually from the Actions tab.
7. Open `http://EC2_PUBLIC_DNS_OR_IP`.

## Jenkins deployment

See [jenkins/README.md](jenkins/README.md). GitHub Actions deployment is
manual-only after Jenkins is enabled, so a merged PR triggers only the Jenkins
pipeline.

Never commit `.env`, API keys, SSH private keys, or the SQLite database.

## MySQL user-input storage

The EC2 deployment includes MySQL 8.4 as a separate Docker Compose service.
MySQL stores only user-provided configuration and discussion inputs in the
`user_inputs` table. Agent chat messages remain in SQLite.

The MySQL Docker volume `mysql_data` persists inputs across container restarts.
It has no separate AWS RDS fee; cost is limited to the existing EC2 instance,
root disk, and any additional EBS volume usage.

Required GitHub secrets:

- `MYSQL_DATABASE`
- `MYSQL_USER`
- `MYSQL_PASSWORD`
- `MYSQL_ROOT_PASSWORD`

## Private records page

The database grid is available only at `/records` and is not linked from the
public application page. Set `ADMIN_RECORDS_PASSWORD` to require a password
before viewing records.
