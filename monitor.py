#!/usr/bin/env python3
"""
Rideau Winter Trail Grooming Monitor - Cloud Version
Checks for fresh grooming and sends email notifications
"""

import requests
from bs4 import BeautifulSoup
import json
import os
from datetime import datetime
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
import smtplib
import time

# Configuration from environment variables
URL = "https://nordic-pulse.com/ski-areas/CA/ON/Rideau-Winter-Trail"
STATE_FILE = "trail_state.json"

# Email config from environment
EMAIL_TO = os.getenv('EMAIL_TO')
EMAIL_FROM = os.getenv('EMAIL_FROM')
SMTP_SERVER = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
SMTP_USER = os.getenv('SMTP_USER')
SMTP_PASSWORD = os.getenv('SMTP_PASSWORD')
CHECK_INTERVAL = int(os.getenv('CHECK_INTERVAL_MINUTES', '60'))  # Default: hourly

def fetch_grooming_status():
    """Fetch current grooming status from Nordic Pulse"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        response = requests.get(URL, headers=headers, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')
        
        trails = []
        rows = soup.find_all('tr')
        
        for row in rows:
            cols = row.find_all('td')
            if len(cols) >= 4:
                trail_name = cols[0].get_text(strip=True)
                distance = cols[1].get_text(strip=True)
                last_groomed = cols[3].get_text(strip=True)
                
                if trail_name and last_groomed and trail_name != 'Trail Name':
                    trails.append({
                        'name': trail_name,
                        'distance': distance,
                        'last_groomed': last_groomed
                    })
        
        return trails
    except Exception as e:
        print(f"❌ Error fetching data: {e}")
        return None

def load_previous_state():
    """Load previous grooming state from file"""
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, 'r') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_state(trails):
    """Save current state to file"""
    state = {
        trail['name']: trail['last_groomed'] 
        for trail in trails
    }
    state['_last_check'] = datetime.now().isoformat()
    
    with open(STATE_FILE, 'w') as f:
        json.dump(state, f, indent=2)

def find_newly_groomed(current_trails, previous_state):
    """Find trails that have been groomed since last check"""
    newly_groomed = []
    
    for trail in current_trails:
        trail_name = trail['name']
        current_groom_time = trail['last_groomed']
        previous_groom_time = previous_state.get(trail_name)
        
        # If we have a previous time and it's different, trail was groomed
        if previous_groom_time and current_groom_time != previous_groom_time:
            newly_groomed.append(trail)
    
    return newly_groomed

def send_email_notification(newly_groomed_trails):
    """Send email notification about newly groomed trails"""
    
    if not newly_groomed_trails:
        return
    
    if not all([EMAIL_TO, EMAIL_FROM, SMTP_USER, SMTP_PASSWORD]):
        print("⚠️  Email not configured - skipping notification")
        return
    
    # Create message
    msg = MIMEMultipart('alternative')
    msg['Subject'] = f"🎿 Rideau Winter Trail Groomed! ({len(newly_groomed_trails)} trails)"
    msg['From'] = EMAIL_FROM
    msg['To'] = EMAIL_TO
    
    # Text version
    text_body = "Rideau Winter Trail - Fresh Grooming Alert!\n\n"
    text_body += f"The following trails have been freshly groomed:\n\n"
    
    # HTML version
    html_body = """
    <html>
    <head>
        <style>
            body { font-family: Arial, sans-serif; }
            table { border-collapse: collapse; width: 100%; max-width: 600px; }
            th { background-color: #4CAF50; color: white; padding: 12px; text-align: left; }
            td { padding: 10px; border-bottom: 1px solid #ddd; }
            tr:hover { background-color: #f5f5f5; }
            .header { color: #333; }
            .footer { color: #666; font-size: 12px; margin-top: 20px; }
        </style>
    </head>
    <body>
        <h2 class="header">🎿 Rideau Winter Trail - Fresh Grooming Alert!</h2>
        <p>The following trails have been freshly groomed:</p>
        <table>
            <tr>
                <th>Trail Name</th>
                <th>Distance</th>
                <th>Last Groomed</th>
            </tr>
    """
    
    for trail in newly_groomed_trails:
        text_body += f"  • {trail['name']} ({trail['distance']}) - Groomed: {trail['last_groomed']}\n"
        html_body += f"""
            <tr>
                <td><strong>{trail['name']}</strong></td>
                <td>{trail['distance']}</td>
                <td>{trail['last_groomed']}</td>
            </tr>
        """
    
    html_body += f"""
        </table>
        <p><a href="{URL}" style="color: #4CAF50; text-decoration: none;">📊 View full trail report</a></p>
        <p class="footer">
            Checked at: {datetime.now().strftime("%Y-%m-%d %I:%M %p")} EST<br>
            Monitoring powered by Rideau Trail Cloud Monitor
        </p>
    </body>
    </html>
    """
    
    # Attach both versions
    part1 = MIMEText(text_body, 'plain')
    part2 = MIMEText(html_body, 'html')
    msg.attach(part1)
    msg.attach(part2)
    
    # Send email
    try:
        with smtplib.SMTP(SMTP_SERVER, SMTP_PORT) as server:
            server.starttls()
            server.login(SMTP_USER, SMTP_PASSWORD)
            server.send_message(msg)
        print(f"✅ Email sent successfully to {EMAIL_TO}")
        return True
    except Exception as e:
        print(f"❌ Error sending email: {e}")
        return False

def check_trails():
    """Main monitoring function - single check"""
    print(f"\n{'='*60}")
    print(f"🔍 Checking at {datetime.now().strftime('%Y-%m-%d %I:%M %p')} EST")
    print(f"{'='*60}")
    
    # Fetch current status
    current_trails = fetch_grooming_status()
    
    if not current_trails:
        print("❌ Could not fetch trail data - will retry next cycle")
        return
    
    print(f"📊 Found {len(current_trails)} trails")
    
    # Load previous state
    previous_state = load_previous_state()
    
    # Find newly groomed trails
    newly_groomed = find_newly_groomed(current_trails, previous_state)
    
    if newly_groomed:
        print(f"\n✨ {len(newly_groomed)} newly groomed trails detected!")
        for trail in newly_groomed:
            print(f"   🎿 {trail['name']} ({trail['distance']}) - {trail['last_groomed']}")
        
        # Send notification
        if send_email_notification(newly_groomed):
            print("📧 Notification sent!")
    else:
        if previous_state and '_last_check' in previous_state:
            print("ℹ️  No new grooming since last check")
        else:
            print("ℹ️  First run - establishing baseline (no notification sent)")
    
    # Save current state
    save_state(current_trails)
    print("💾 State saved for next check")

def main():
    """Main loop - runs continuously"""
    print("🎿 Rideau Winter Trail Grooming Monitor - Cloud Edition")
    print("=" * 60)
    print(f"📧 Notifications will be sent to: {EMAIL_TO or 'NOT CONFIGURED'}")
    print(f"⏰ Check interval: Every {CHECK_INTERVAL} minutes")
    print(f"🌐 Monitoring: {URL}")
    print("=" * 60)
    
    if not EMAIL_TO:
        print("\n⚠️  WARNING: Email not configured!")
        print("Set EMAIL_TO environment variable to receive notifications")
    
    # Run continuously
    while True:
        try:
            check_trails()
        except Exception as e:
            print(f"❌ Unexpected error: {e}")
        
        # Wait for next check
        wait_seconds = CHECK_INTERVAL * 60
        print(f"\n💤 Sleeping for {CHECK_INTERVAL} minutes...")
        print(f"Next check at: {datetime.fromtimestamp(time.time() + wait_seconds).strftime('%I:%M %p')}")
        time.sleep(wait_seconds)

if __name__ == "__main__":
    main()
