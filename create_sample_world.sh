#!/bin/bash

# Script to create a sample world state with locations, factions, and timeline
# Usage: ./create_sample_world.sh YOUR_AUTH_TOKEN YOUR_PROJECT_ID

TOKEN=$1
PROJECT_ID=$2

if [ -z "$TOKEN" ] || [ -z "$PROJECT_ID" ]; then
  echo "Usage: ./create_sample_world.sh YOUR_AUTH_TOKEN YOUR_PROJECT_ID"
  echo ""
  echo "To get your auth token:"
  echo "1. Login at http://localhost:3000"
  echo "2. Open browser dev tools (F12)"
  echo "3. Go to Application/Storage -> Local Storage"
  echo "4. Copy the value of 'access_token'"
  echo ""
  echo "To get your project ID:"
  echo "1. Open a project in the browser"
  echo "2. Look at the URL: http://localhost:3000/projects/YOUR_PROJECT_ID"
  exit 1
fi

echo "Creating sample world state..."

curl -X POST http://localhost:8000/api/world-states \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{
    \"project_id\": \"$PROJECT_ID\",
    \"name\": \"The Kingdom of Eldoria\",
    \"description\": \"A vast medieval fantasy kingdom with ancient magic and political intrigue\",
    \"locations\": [
      {\"name\": \"Capital City - Eldor\", \"description\": \"The magnificent capital with towering spires and bustling markets\", \"type\": \"city\"},
      {\"name\": \"Dark Forest of Shadows\", \"description\": \"Mysterious ancient forest where few dare to venture\", \"type\": \"wilderness\"},
      {\"name\": \"Mountain Fortress\", \"description\": \"Strategic military outpost guarding the northern border\", \"type\": \"fortress\"},
      {\"name\": \"Crystal Caverns\", \"description\": \"Underground network of caves with magical crystals\", \"type\": \"dungeon\"},
      {\"name\": \"Coastal Port - Seahaven\", \"description\": \"Thriving port city with international trade\", \"type\": \"city\"}
    ],
    \"factions\": [
      {\"name\": \"Royal Guard\", \"alignment\": \"lawful good\", \"description\": \"Elite protectors of the crown\", \"influence\": 85},
      {\"name\": \"Shadow Thieves Guild\", \"alignment\": \"chaotic neutral\", \"description\": \"Underground network of skilled thieves\", \"influence\": 60},
      {\"name\": \"Mage Council\", \"alignment\": \"neutral good\", \"description\": \"Ancient order of powerful wizards\", \"influence\": 75},
      {\"name\": \"Merchant Alliance\", \"alignment\": \"lawful neutral\", \"description\": \"Powerful trading consortium\", \"influence\": 70}
    ],
    \"timeline\": [
      {\"date\": \"Year 1\", \"event\": \"Kingdom Founded\", \"description\": \"King Eldor I establishes the kingdom\"},
      {\"date\": \"Year 100\", \"event\": \"Great War Begins\", \"description\": \"Conflict with neighboring kingdoms erupts\"},
      {\"date\": \"Year 150\", \"event\": \"Peace Treaty Signed\", \"description\": \"End of the Great War\"},
      {\"date\": \"Year 200\", \"event\": \"Discovery of Magic Crystals\", \"description\": \"Ancient crystals found in mountain caves\"},
      {\"date\": \"Year 300\", \"event\": \"Current Era\", \"description\": \"Present day - tensions rising again\"}
    ],
    \"rules\": {
      \"magic_system\": \"Crystal-based magic requiring attunement\",
      \"technology_level\": \"Medieval with magical enhancements\",
      \"government\": \"Constitutional monarchy with noble houses\"
    }
  }"

echo ""
echo "Done! Refresh your browser to see the world state."
