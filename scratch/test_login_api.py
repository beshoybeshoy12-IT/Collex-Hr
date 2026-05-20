import requests
import json

url = "http://localhost:8000/api/v1/auth/login/"
payload = {
    "email": "beshoy@bahaa.com",
    "password": "Beshoy@12345"
}
headers = {
    "Content-Type": "application/json"
}

try:
    response = requests.post(url, data=json.dumps(payload), headers=headers)
    print(f"Status Code: {response.status_code}")
    print("Response JSON:")
    print(json.dumps(response.json(), indent=2))
except Exception as e:
    print(f"Error: {e}")
    if hasattr(e, 'response') and e.response:
        print(f"Response Body: {e.response.text}")
