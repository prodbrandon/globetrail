# GlobeTrail codebase index

Indexed from `main` at commit `683ff77` (UI v1.0.5) on November 30, 2026, plus the last pre-REST tree at `72a8514` (`v1 REST` parent). This is the map for the revamp. The build order that uses it is [REVAMP.md](./REVAMP.md).

GlobeTrail is a hackathon travel planner (SunHacks 2025, team: Brandon Lim, Saahir Khan, Sahil Pai, Sourish Tiwari). The README still describes an agent that writes itineraries. The running app is a globe and a chat sidebar that search flights, hotels, and attractions, then render cards. The agent that used to sit between those two things was deleted when the backend was rewritten as one FastAPI file.

## What is actually running

| Surface | Path | What it does |
| --- | --- | --- |
| Product | `/` in `app/page.tsx` | Full-viewport globe (3/5) and chat (2/5). On viewports under 768px the chat is a bottom sheet. |
| Marketing | `/home` in `app/home/page.tsx` | Header plus particle hero. Links out to the Devpost and GitHub. The logo routes back to `/`. |
| API | `backend/main.py` (1,296 lines) | FastAPI. One process, no package layout, no persistence. |
| Hosted API the UI calls | `https://globetrail-ysb8.onrender.com` | Hardcoded in `components/chatbot-section.tsx`. Local `uvicorn` is only mentioned in an error string. |
| Public site named in CORS | `https://globetrail.us` | Allowed origin. This repo has no deploy config for it. |

There is no database, no auth, no Dockerfile, no Terraform, no `.env.example`, and no test suite. `API_test.py` is a manual script that hits Gemini, SerpAPI, and Google Places with keys from `.env`. `next.config.mjs` sets `ignoreDuringBuilds` and `ignoreBuildErrors`, so `next build` will succeed with type errors.

## Current request path

```
City click on the globe
        │
        ▼
app/page.tsx  handleFlightSearchFromGlobe
        │
        ▼
ChatbotSection.handleFlightSearchFromGlobe
        │  builds a sentence ("Round trip flights from X to Y, departing <today+30>")
        ▼
NaiveBayesChatClassifier.analyzeComprehensive   (browser)
        │
        ├── flights ──► POST /api/flights/search
        ├── hotels  ──► POST /api/hotels/search
        ├── places  ──► POST /api/places/search
        └── other   ──► POST /api/chat/natural
                              │
                              ▼
                    Gemini 2.5 Flash parses the sentence into airport codes
                              │
                              ▼
                    SerpAPI google_flights / google_hotels
                    Google Geocoding + Places Nearby Search (tourist_attraction)
                              │
                              ▼
                    Cards rendered in the chat. Nothing is saved.
```

`POST /api/travel/search` does the same three searches on the server and is never called by the UI.

## Frontend, file by file

Product code is small. Most of `components/ui` and `components/home/ui` is unused shadcn scaffolding, duplicated.

| File | Lines | Role |
| --- | --- | --- |
| `app/page.tsx` | 194 | Globe plus chat layout. Mobile sheet, swipe-to-close. |
| `app/layout.tsx` | 36 | Geist fonts, Vercel Analytics, favicon. |
| `app/home/page.tsx` | 13 | Marketing page. |
| `components/home/hero.tsx` | 212 | Canvas particle field and the "AI travel agent" pitch. |
| `components/home/header.tsx` | 55 | Devpost, GitHub, logo. |
| `components/react-globe-earth.tsx` | 531 | `react-globe.gl`. The live globe. |
| `components/rotating-earth.tsx` | 620 | Older D3/Three earth. `useReactGlobe` is hardcoded `true`, so this component is not mounted. |
| `components/chatbot-section.tsx` | 1,315 | Chat, routing, fetch calls, card rendering. |
| `lib/airport-cities.ts` | 201 | 146 cities with lat/lng, country, IATA, continent. |
| `lib/naive-bayes-classifier.ts` | 161 | Keyword scorer. The name is historical. There is no trained model. |
| `lib/utils.ts` | — | `cn()` helper. |

### Globe behavior worth keeping

`components/react-globe-earth.tsx` already does the interaction the revamp should build on:

- 146 airport cities from `AIRPORT_CITIES`.
- Click to select up to 4 cities. Arcs connect them, capped at 3 segments, colors `#00ff88`, `#ff6b6b`, `#ffd93d`.
- Round-trip versus one-way toggle. Round trip is passed as `roundTripMode` on the first city.
- Auto-rotate, reset, and a mobile menu.
- Day and night textures from the browser's local hour (06:00–18:00 is day). A clock shows the browser timezone.
- `onFlightSearch(locations)` is the only output. The parent turns the clicks into one English sentence.

Multi-city clicks are flattened. The sentence names the intermediate cities, then the API is given only the first and last airport.

### Chat behavior worth knowing before changing it

`components/chatbot-section.tsx` owns routing that the backend also tries to do.

- Welcome copy promises Paris-in-December, flights under $800, hotels, and activities. Two of those promises are false today: dates in the sentence are discarded (see below), and a budget match is logged and then dropped.
- `NaiveBayesChatClassifier` scores keyword hits. The first non-travel keyword (`weather`, `food`, `what is`, `time`, `news`, …) forces category `other` at confidence 0.9, which sends the turn to the unstructured Gemini fallback and skips live data. "Food in Rome" never reaches a restaurant search. There is no restaurant search.
- `analyzeComprehensive` extracts `$1,200` style budgets and an urgency flag. Neither is sent in the POST body.
- `TravelData` still has `clusters`, `recommendations`, and `restaurants`. Globe and text search both set `restaurants: []`. The restaurant card block renders only when that array is non-empty, so it never renders.
- Messages live in `useState`. Refreshing the page drops the trip.
- `user_id` is the literal `"hackathon_user"`.

## Backend, endpoint by endpoint

All of this is `backend/main.py`. Dependencies are `requirements.txt`: FastAPI 0.115, uvicorn 0.30, aiohttp, pydantic 2.9, python-dotenv, `google-generativeai` 0.8.2.

| Method | Path | Model in | Model out | Live dependency |
| --- | --- | --- | --- | --- |
| `POST` | `/api/flights/search` | `message`, optional `locations`, `trip_type` | flights plus `extracted_params` | Gemini parse, then SerpAPI `google_flights` |
| `POST` | `/api/hotels/search` | `message`, optional date and guest overrides | hotel list plus `search_params` | Gemini parse, then SerpAPI `google_hotels` |
| `POST` | `/api/places/search` | `destination_city` | up to 10 attractions | Google Geocoding, then Places Nearby Search, radius 10 km, type `tourist_attraction` |
| `POST` | `/api/travel/search` | `message`, `user_id`, `conversation_id`, `force_refresh` | intended flights + hotels + places | Calls the three handlers with `asyncio.gather` |
| `POST` | `/api/chat/natural` | `message`, optional `error_context` | prose, `is_fallback: true` | Gemini only. `error_context` is accepted and ignored. |
| `GET` | `/api/health` | — | which keys are present, not whether the upstreams answer | env vars |
| `GET` | `/` | — | hackathon greeting | — |

Keys read from the environment: `GEMINI_API_KEY`, `SERP_API_KEY`, `GOOGLE_PLACES_API_KEY`.

Gemini is `gemini-2.5-flash`, called three separate times with three near-copies of the same prompt:

- `parse_flight_request`
- `parse_flight_request_with_locations`
- `parse_enhanced_travel_request`

A fourth call, `generate_natural_language_response`, writes a 400-word travel blurb with no tools and no citations. That is the entire "live LLM" today. It does not choose tools, it does not see prior turns, and it does not see the cards it is supposed to explain.

### Bugs that will waste the first implementation week

These are in the current file. Fix them before adding surface area. They are called out here so the revamp does not re-implement around them.

1. **User dates are thrown away.** All three parse prompts contain `outbound_date: ALWAYS set to {default_outbound}` where `default_outbound` is today plus 30 days. "Paris in December" becomes a date about a month out. The globe does the same thing in `handleFlightSearchFromGlobe` before the request is even sent.
2. **Clarification responses do not match their models.** `validate_travel_params` builds a follow-up question, and the handlers return `needs_clarification`, `follow_up_question`, and `missing_info`. None of those fields exist on `FlightSearchResponse`, `HotelSearchResponse`, or `PlacesSearchResponse`. Pydantic v2 rejects unexpected constructor arguments, so the clarification branch raises instead of asking the question.
3. **`/api/travel/search` cannot return its payload.** `CombinedTravelResponse` declares `success`, `data`, `error`, `places`. The handler returns `flights=`, `hotels=`, `search_params=`, and the same clarification fields. Two `except` blocks after the `return` (around lines 1084–1092) are unreachable.
4. **`format_hotel_data` drops a booking option.** The `booking_options` branch appends the raw `option` dict, not the normalized `booking_option`.
5. **One airport per city, chosen inside the prompt.** The model is told `NYC->JFK`, `Tokyo->NRT`, and so on. `lib/airport-cities.ts` already has the IATA code for every dot on the globe, and the globe does not send it. Newark, Haneda, Orly, and Gatwick cannot be selected.
6. **Budget never reaches a filter.** The classifier extracts it. The backend prompts do not. SerpAPI is not passed a price ceiling.
7. **Search results are not cached.** Every card refresh is a SerpAPI call plus a Gemini call. SerpAPI is billed in dollars, and those dollars are not AWS credits.

## What the original agent did, and where it went

Commit `432bb81` (`v2 REST`, September 28, 2025) deleted the agent and the MCP processes. The last complete copy is `72a8514`. Do not restore that process model. Do restore the behavior. The behavior is the gap between the README and the app.

### Deleted Python modules

| Module | Responsibility to bring back |
| --- | --- |
| `backend/gemini_client.py` `GeminiTravelAgent` | `plan_trip` with a conversation id. Classified the turn as `NEW_DATA` versus `EXISTING_DATA` so follow-ups ("tell me more about the first hotel") did not re-hit suppliers. Parsed destination, departure, budget, travelers, dates, interests. Gathered flights, hotels, activities, and restaurants. Built price clusters. Wrote a recommendation grounded in that payload. In-memory only. |
| `backend/mcp_manager.py` | Spawned six Node processes and called their `/call-tool` HTTP endpoints. This is the part to leave deleted. |
| `backend/simple_mcp_manager.py` | Same idea, plus a mock payload when a process was down. |
| `backend/smart_input_analyzer.py` | Fast intent, entity, urgency, and complexity pass, and a `should_use_gemini` gate so short commands skipped the model. |
| `backend/performance_monitor.py` | Request timing and a 1,000-entry TTL cache (`SmartCache`). |

`POST /api/plan-trip` was the only product endpoint. Body: `message`, `user_id`, `conversation_id`, `force_refresh`. Response: `{ request, travel_data, clusters, recommendations, used_cache, conversation_id }`. The current chat types (`clusters`, `recommendations`, `budget`, `interests`) were shaped for this response and were never re-pointed at the REST search endpoints.

### Deleted MCP servers (`mcp-servers/`)

Each was an Express process with `POST /call-tool`. Real APIs were optional. Missing keys returned mock businesses ("The Golden Spoon", "Grand Plaza Hotel"). That fallback is why the demo always looked full and why the data could not be trusted.

| Server | Port role | Tools | Intended supplier |
| --- | --- | --- | --- |
| `flight-server.js` | flights | `search_flights`, `get_flight_details` | Amadeus, about 2,000 calls/month on the free tier they targeted |
| `hotel-server.js` | hotels | `search_hotels`, `get_hotel_details`, `check_availability` | Booking.com, never finished. Places was the live path. |
| `activity-server.js` | things to do | `search_activities`, `get_activity_details`, `book_activity` | GetYourGuide. Booking was a stub. |
| `restaurant-server.js` | food | `search_restaurants`, `get_restaurant_details`, `make_reservation`, `get_menu` | Yelp Fusion, 5,000 calls/day free tier |
| `clustering-server.js` | the itinerary step | `cluster_itinerary`, `optimize_route`, `suggest_groupings` | Google geocoding for the route, then price bands and interest groups (culture, adventure, food, relaxation) |
| `search-server.js` | prose with sources | `search_web`, `search_travel_info`, `search_local_attractions`, `search_travel_tips` | Web search |
| `fallback-server.js` | mock safety net | flights, hotels, activities, route, tips | Static templates |

`mcp-servers/README.md` in that commit is still the right supplier shortlist: Yelp, Google routes, Amadeus, in that order. Hotels and bookable activities were explicitly "coming soon" and still are.

### Feature ledger

| Capability | Original agent (`72a8514`) | Current app (`683ff77`) | Revamp stance |
| --- | --- | --- | --- |
| Natural language trip request | `plan_trip` | Per-domain parsers | One agent, one parse |
| Follow-up on the same trip | Conversation dict plus NEW/EXISTING classifier | None. Every message is a fresh search or a fresh essay. | Persist the trip, classify the turn |
| Itinerary and recommendation prose grounded in results | `_generate_contextual_response` | Ungrounded `/api/chat/natural` | The product output |
| Price clusters and interest groupings | `clustering-server` | Types only | Bring back as a function, not a service |
| Flights with price, stops, booking links | Amadeus, often mock | SerpAPI `google_flights`, real | Keep SerpAPI, add Amadeus as the credit-free default |
| Hotels | Mostly mock | SerpAPI `google_hotels`, real | Keep |
| Attractions | Places or mock | Places Nearby, real, top 10 | Keep, and stop asking only for `tourist_attraction` |
| Restaurants | Yelp or mock | UI section that is always empty | Yelp or Places `restaurant` |
| Activities with duration and price | Mock tours | Not fetched | Places plus the model, until a bookable supplier exists |
| Budget | Parsed and stored on the request | Extracted in the browser, discarded | A hard filter and a day-by-day split |
| Dates the user typed | Parsed | Overwritten with today+30 | Parse them |
| Globe as the route | Not in that tree yet | Select, connect, search | Drive the saved itinerary, not a one-shot sentence |
| Multi-city | Not a first-class search | Sentence only | One search per leg |
| Caching | In-process `SmartCache` and conversation cache | None | DynamoDB TTL. Required before any public URL. |
| Accounts, saved trips | `user_id` string | `hackathon_user` | Cognito plus one trip table |
| Collaboration, booking, mobile app | Listed as "what's next" in the README | Not started | Not in the first build |

## Runtime and repo facts

- Package name is still `my-v0-project`. Scripts: `dev`, `build`, `start`, `lint`. No test script.
- Next 16, React 18, Tailwind 4, Radix, `react-globe.gl`, `three`, `d3`, `framer-motion`, `zod`.
- `pnpm-lock.yaml` and `package-lock.json` are both committed. Pick one lockfile when dependencies next change.
- `.gitignore` ignores `.env*` and `mcp-servers/node_modules`, which is a leftover from the deleted servers.
- `globetrail` at the repo root is an empty directory.
- Python cache directories are committed under `backend/__pycache__` and `__pycache__`.
- CORS allows `globetrail.us`, `www.globetrail.us`, and `http://localhost:3000`.

## Index of the revamp, in one paragraph

Keep the globe, the 146-city table, the SerpAPI flight and hotel formatting, and the Places client. Replace the browser keyword router and the four Gemini prompts with one tool-using model. Persist the trip the original `GeminiTravelAgent` kept in a dict. Fill restaurants, clusters, and recommendations, which the chat component already knows how to render. Spend the AWS credits on Bedrock tokens and a small API, and spend supplier quota only on cache misses.
