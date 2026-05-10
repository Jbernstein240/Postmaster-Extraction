import os.path
import csv
import datetime
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# If modifying these scopes, delete the file token.json.
SCOPES = ['https://www.googleapis.com/auth/postmaster.readonly']

def get_credentials():
    creds = None
    # The file token.json stores the user's access and refresh tokens, and is
    # created automatically when the authorization flow completes for the first
    # time.
    if os.path.exists('token.json'):
        creds = Credentials.from_authorized_user_file('token.json', SCOPES)
    # If there are no (valid) credentials available, let the user log in.
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                'credentials.json', SCOPES)
            creds = flow.run_local_server(port=0)
        # Save the credentials for the next run
        with open('token.json', 'w') as token:
            token.write(creds.to_json())
    return creds

def extract_domain_data(service, domain_name):
    safe_domain = domain_name.replace('domains/', '')
    print(f"Fetching traffic stats for {safe_domain}...")
    parent = domain_name  # The API requires the 'domains/' prefix
    
    try:
        # Fetch data for the last 30 days
        today = datetime.date.today()
        start_date = today - datetime.timedelta(days=30)
        
        response = service.domains().trafficStats().list(
            parent=parent,
            startDate={'year': start_date.year, 'month': start_date.month, 'day': start_date.day},
            endDate={'year': today.year, 'month': today.month, 'day': today.day}
        ).execute()
        
        stats = response.get('trafficStats', [])
        if not stats:
            print(f"No traffic stats found for {safe_domain}.")
            return
            
        # Determine CSV filename
        filename = f"{safe_domain}_postmaster_data.csv"
        
        # We need to flatten the response slightly for CSV
        # The API returns nested objects for date (e.g., {'year': 2026, 'month': 5, 'day': 1})
        flat_stats = []
        for stat in stats:
            flat_stat = {}
            for key, value in stat.items():
                # Format the name field simply to date if it exists
                if key == 'name':
                    # Extract date string from name if desired, or keep as is
                    flat_stat[key] = value
                else:
                    flat_stat[key] = value
            flat_stats.append(flat_stat)
            
        # Since 'name' contains the date in a long string (e.g. domains/example.com/trafficStats/20260501),
        # let's extract a clean date.
        for flat_stat in flat_stats:
            if 'name' in flat_stat:
                try:
                    # domains/example.com/trafficStats/20260501
                    date_str = flat_stat['name'].split('/')[-1]
                    flat_stat['Date'] = f"{date_str[:4]}-{date_str[4:6]}-{date_str[6:]}"
                except:
                    pass
        
        # Determine headers based on the data we received
        headers = set()
        for stat in flat_stats:
            headers.update(stat.keys())
            
        headers = sorted(list(headers))
        # Organize headers nicely
        if 'name' in headers:
            headers.remove('name')
        if 'Date' in headers:
            headers.remove('Date')
            headers.insert(0, 'Date')
            
        with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=headers)
            writer.writeheader()
            for stat in flat_stats:
                # remove 'name' to keep it clean
                if 'name' in stat:
                    del stat['name']
                writer.writerow(stat)
                
        print(f"Successfully saved {filename}")
        
    except Exception as e:
        print(f"An error occurred while fetching {safe_domain}: {e}")

def main():
    if not os.path.exists('credentials.json'):
        print("ERROR: credentials.json not found!")
        print("Please place the credentials.json file downloaded from Google Cloud in this folder.")
        return
        
    creds = get_credentials()
    try:
        service = build('gmailpostmastertools', 'v1', credentials=creds)

        print("Fetching verified domains...")
        results = service.domains().list().execute()
        domains = results.get('domains', [])

        if not domains:
            print('No domains found in your Postmaster account.')
            return

        print("Domains found:")
        for domain in domains:
            print(f"- {domain.get('name').replace('domains/', '')}")
            
        print("\nStarting extraction...")
        for domain in domains:
            extract_domain_data(service, domain.get('name'))
            
    except Exception as e:
        print(f"An error occurred: {e}")

if __name__ == '__main__':
    main()
