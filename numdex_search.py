import requests
import json
import sys

FIREBASE_URL = "https://numdex-default-rtdb.firebaseio.com/.json"

def get_config():
    try:
        response = requests.get(FIREBASE_URL)
        response.raise_for_status()
        data = response.json()
        return data.get("api_key"), data.get("base_url")
    except Exception as e:
        print(f"Error fetching config: {e}")
        return None, None

def search(query):
    api_key, base_url = get_config()
    
    if not api_key or not base_url:
        print("Failed to retrieve API configuration.")
        return

    # Construct the full URL
    # The base_url from firebase is "http://31.97.224.236:8000/api/search?q="
    # The app appends the query, then "&key=", then the api_key.
    # Logic from MainActivity.java line 166: str2 + strTrim + "&key=" + str
    
    full_url = f"{base_url}{query}&key={api_key}"
    
    print(f"Searching for: {query}")
    # print(f"URL: {full_url}") # Uncomment for debugging

    try:
        response = requests.get(full_url)
        response.raise_for_status()
        results = response.json()
        
        # The app expects a "results" array (line 177)
        if "results" in results:
            for item in results["results"]:
                print("-" * 20)
                print(f"Name: {item.get('name', 'N/A')}")
                print(f"Mobile: {item.get('mobile', 'N/A')}")
                print(f"Father Name: {item.get('father_name', 'N/A')}")
                print(f"Email: {item.get('email', 'N/A')}")
                print(f"Circle: {item.get('circle', 'N/A')}")
                print(f"Alternate Mobile: {item.get('alternate_mobile', 'N/A')}")
                print(f"Address: {item.get('address', 'N/A')}")
                print(f"Aadhar: {item.get('aadhar', 'N/A')}")
                print("-" * 20)
        else:
            print("No 'results' key found in response.")
            print(json.dumps(results, indent=2))

    except Exception as e:
        print(f"Error performing search: {e}")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python3 numdex_search.py <query>")
    else:
        search(sys.argv[1])
