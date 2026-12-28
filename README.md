## ShiftSaver Voice
ShiftSaver Voice is an AI-powered staffing application that automates caregiver call-offs, identifies and ranks eligible replacement candidates, and places outbound calls until the shift is filled or escalated to a supervisor.

## About

## Team Members
- [@vaishvi-patel-hub](https://github.com)
- [@NeefMan](https://github.com)
- [@SaishreeR](https://github.com)
- [@priya220405-eng](https://github.com)
- [@kimberlin-oss](https://github.com)

## Setup and Installation
1. Install Python 3.11 or newer and [ngrok](https://ngrok.com/download). From the project root, create a virtual environment and install the dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

   On Windows PowerShell, activate it with `.venv\Scripts\Activate.ps1` instead.

2. Rename `example.env` to `.env` in the project root. Start with this local test configuration and replace the placeholder values with your own before connecting Retell:

   ```dotenv
   RETELL_API_KEY=your_retell_api_key
   RETELL_FROM_NUMBER=+10000000000
   RETELL_VERIFY_SIGNATURE=true
   ```

   Keep `.env` private. It is recommended to leave `RETELL_VERIFY_SIGNATURE=true` for security purposes.

3. Start the API (activate the virtual environment in this terminal):

   ```bash
   fastapi dev app/main.py --port 8000
   ```

   Check the API at [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health).

   `data/state.example.json` is the empty state template kept in Git. The app creates `data/state/state.json` on first run; that live file is ignored by Git, so call data and other runtime changes will not appear in future commits.

4. Authenticate ngrok once using an [ngrok authtoken](https://dashboard.ngrok.com/get-started/your-authtoken), then expose the API in a second terminal (activate the virtual environment in this terminal as well):

   ```bash
   ngrok config add-authtoken YOUR_TOKEN
   ngrok http 8000
   ```

   Copy the HTTPS forwarding URL shown by ngrok, then in Retell, paste it into the `base_url` found in `Global Settings/Security & fallback settings/Defualt Dynamic Variables`.

## Project Highlights

## How it Works
