LIVE MOTION DASHBOARD - STARTER

1. Copy live_dashboard.py and requirements.txt into your MNF_Assignment folder.

2. In VS Code, open the MNF_Assignment terminal and run:
   py -m pip install -r requirements.txt

3. Close Arduino Serial Monitor.

4. Run:
   py -m streamlit run live_dashboard.py

5. The browser dashboard opens. Set the ESP32 port (previously COM10),
   keep baud at 115200, then click Connect.

6. Live-only mode:
   Leave "Save this session" OFF. The dashboard keeps only the latest
   1,200 samples in application RAM for plotting and does not create a CSV.

7. Save mode:
   Turn "Save this session" ON and enter a folder path. For Google Drive,
   use a folder inside the Google Drive for desktop location in File Explorer.
   Drive for desktop syncs that folder; this app does not sign in to Google.

IMPORTANT:
- Current firmware starts an automatic 30-second session after laptop time sync.
- This dashboard is designed to display that existing stream and preserve the
  original metadata, sample lines, H hash lines, and #end line when saving.
- After saving, run your existing verify.py against the CSV.
- The live motion threshold is only a preliminary alert, not a validated
  drop detector.
- Do not open Arduino Serial Monitor and the dashboard on the same COM port.
