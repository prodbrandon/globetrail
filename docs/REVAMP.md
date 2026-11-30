# GlobeTrail revamp: what to build first

This is the implementation plan for a GlobeTrail that has a live tool-using model and the features the current app and the original agent each got halfway to. The inventory behind every claim is [CODEBASE_INDEX.md](./CODEBASE_INDEX.md).

The constraint is **$350 in AWS credits, once**. Supplier APIs (SerpAPI, Google, Yelp, Amadeus) are not paid by those credits. A NAT gateway, an always-on load balancer, RDS, and a provisioned Bedrock model would spend the grant on idle hours. The plan below keeps the AWS bill on tokens and one small API process.

## Product target

A person opens the globe, picks cities or types a sentence, and gets back one saved trip:

- flights and hotels that match the dates and the budget they actually gave
- a day-by-day plan whose stops are real places, with food in the day, not a separate empty card
- a short recommendation that cites those results
- a follow-up ("swap the hotel", "more time on day 2", "what about the first flight") that edits the saved trip instead of starting over

The globe shows that trip. The chat edits it. Search cards stay, as evidence under each day, not as the product.

Out of scope until this works: in-app booking and payments, a native app, live multiplayer cursors, and anything that needs a contract with an airline or a hotel chain. The README's "what's next" list can wait.

## Where the $350 goes

Planning figures, not a quote. Prices move. Recheck Bedrock and App Runner before the first deploy.

| Piece | Choice | Why it fits the grant | Planning cost |
| --- | --- | --- | --- |
| Model | Amazon Bedrock, on-demand. Default **Amazon Nova Lite** for tool routing and parsing. **Nova Pro** or **Claude Haiku** only for the final itinerary paragraph. | No hourly charge. A trip turn is a few thousand tokens. Nova Lite is well under a cent per turn, so the grant covers a long private beta even if the prose model is Haiku. | Usage. Budget **$80** of the grant as the model ceiling and alarm there. |
| API | App Runner, one service, 0.25 vCPU / 0.5 GB, scale to 1 max while it is just you. | Runs the existing FastAPI app. No ALB, no NAT, no cluster. | About **$7–15 / month** if it stays up. |
| Web | Amplify Hosting or CloudFront + S3 for the Next app. | The globe is static-friendly. Do not put Next and FastAPI on two always-on containers. | About **$0–5 / month** at this traffic. |
| Trips and cache | DynamoDB on-demand, TTL on the search cache. | Replaces the in-memory dict from `GeminiTravelAgent` and the deleted `SmartCache`. | About **$1–5 / month**. |
| Sign-in | Cognito user pool, no social IdPs yet. | The free tier covers a private beta. | **$0** under 50,000 monthly active users. |
| Files | S3 for exported itineraries. | One bucket, no transfer acceleration. | Under **$1 / month**. |
| Logs | CloudWatch, 7-day retention, one alarm on Bedrock spend. | Skip X-Ray and Container Insights. | About **$2–5 / month**. |

Do not create: NAT gateway (~$32 / month plus data), Application Load Balancer (~$16–22 / month), RDS, ElastiCache, OpenSearch, EKS, SageMaker, or Bedrock provisioned throughput. Those four managed-service lines would consume the grant in roughly three months with the model barely used.

A lean stack that is left running is about **$15–30 / month** before tokens. Against $350 that is on the order of a year of hosting, with most of the grant left for Bedrock. If the App Runner service is paused when nobody is on it, hosting drops further and tokens dominate, which is the point.

### Money that is not AWS

Cap these in code. They will outspend the credits if every keystroke hits them.

| Supplier | Role in the revamp | Guard |
| --- | --- | --- |
| SerpAPI `google_flights` and `google_hotels` | Keep. This is the only real flight and hotel data in the current app. | Cache key = route + dates + pax, TTL 6 hours. Refuse a search that is missing a date rather than defaulting. |
| Google Places + Geocoding | Keep for attractions and as the restaurant fallback. Google's own monthly credit is separate from AWS. | One geocode per city per day. Nearby Search once per city per category, not once per chat turn. |
| Amadeus Self-Service | Put back in front of SerpAPI for flights. It was the original supplier and its test quota does not touch the AWS grant. | Call SerpAPI only when Amadeus returns nothing. |
| Yelp Fusion | Restaurants. The original free-tier target was 5,000 calls/day. | Same cache rule as Places. |
| Gemini | Leave as a documented fallback if Bedrock errors. It is no longer the primary model. | Off unless `LLM_PROVIDER=gemini`. |

## Target shape

```
Next.js  (/ globe + chat, /trips/[id])
        │  HTTPS, streaming
        ▼
App Runner  FastAPI
        │
        ├── Bedrock Converse, tool use
        │       tools: search_flights, search_hotels, search_places,
        │              search_restaurants, save_itinerary, update_itinerary
        ├── DynamoDB
        │       trips, messages, search_cache (TTL)
        └── suppliers, only on cache miss
                Amadeus → SerpAPI
                SerpAPI hotels
                Google Places
                Yelp
```

One Python process. Tools are functions in that process. The six Node MCP servers stay deleted. Their tool names are the right seams (`search_flights`, `search_restaurants`, `cluster_itinerary`). Their process-per-tool layout is why the agent was hard to run and got replaced.

Suggested layout once Phase 1 starts. Do not create empty packages ahead of the phase that fills them.

```
backend/
  main.py                 # routes only
  agent/
    loop.py               # Bedrock converse + tool dispatch
    prompts.py            # one system prompt
  tools/
    flights.py            # current search_flights_serp, Amadeus in front
    hotels.py             # current search_hotels_serp
    places.py             # current get_places_for_destination
    restaurants.py        # new
    itinerary.py          # cluster + day plan, was clustering-server
  store/
    trips.py              # DynamoDB
    cache.py              # DynamoDB TTL, same idea as SmartCache
  models.py               # the pydantic models, fixed
```

The browser classifier does not choose tools. `NaiveBayesChatClassifier` can stay as a dev-only debug readout. It currently sends "food in Rome" and "what is there to do" to the ungrounded essay endpoint.

## Build order

Each phase is shippable on its own. Start at 0. Do not start 2 until 1 saves a trip and answers a follow-up from that trip.

### Phase 0 — Make the current API tell the truth

No AWS yet. This is the branch to open first. The revamp should not inherit a parser that ignores the sentence.

1. **Honor dates.** Delete the `ALWAYS set outbound_date` instruction in `parse_flight_request`, `parse_flight_request_with_locations`, and `parse_enhanced_travel_request`. Resolve "December", "next Friday", and "in two weeks" against today's date. If the date is still ambiguous, return a clarification instead of today+30. In `components/chatbot-section.tsx`, stop pre-baking today+30 into the globe sentence. Send the cities, their IATA codes from `AIRPORT_CITIES`, and `roundTripMode`, and let the agent apply dates from the chat.
2. **Fix the response models** so the clarification branch can return. Add `needs_clarification`, `follow_up_question`, and `missing_info` to the flight, hotel, and places responses. On `CombinedTravelResponse`, add `flights`, `hotels`, and `search_params`, or stop returning them and put everything in `data`. Delete the unreachable `except` blocks at the bottom of `combined_travel_search`.
3. **Pass budget through.** Add `budget` to the search request. Filter formatted flights and hotels above that ceiling before they hit the client. The classifier already pulls `$800` out of the text. Send that number.
4. **One base URL.** `NEXT_PUBLIC_API_BASE_URL`, default `http://localhost:8000`. Replace the four hardcoded `globetrail-ysb8.onrender.com` fetches.
5. **`.env.example`** with `GEMINI_API_KEY`, `SERP_API_KEY`, `GOOGLE_PLACES_API_KEY`, and empty `AWS_*` / `BEDROCK_MODEL_ID` slots. No real values.
6. **Fix `format_hotel_data`** so booking links append the normalized dict.

Exit check: "flights from Phoenix to Tokyo under $900 leaving December 18" returns December 18, only fares at or under $900, and a missing origin returns the follow-up question instead of a 500.

### Phase 1 — One live agent, and a trip that survives refresh

This is the first AWS spend: Bedrock, DynamoDB, App Runner.

**Model loop**

- `bedrock-runtime` `Converse` (or `ConverseStream`) with a tool config. Region: pick one and stay there (`us-west-2` is the natural choice from Phoenix). Enable the model in that region before writing the client.
- System prompt is the travel agent: it may only state prices, times, and place names that a tool returned. If a tool fails, it says so and asks a narrower question. It does not invent a hotel.
- Tools, each a thin wrapper around the Phase 0 functions:
  - `search_flights(origin_iata, dest_iata, outbound, return, adults, children, max_price)`
  - `search_hotels(city, check_in, check_out, adults, children, max_price)`
  - `search_places(city, categories)`
  - `search_restaurants(city, cuisine)` — Places type `restaurant` until a Yelp key exists
  - `get_trip(trip_id)` and `save_trip(trip)`
- Tool results go through the DynamoDB cache before any supplier. Cache miss, then Amadeus, then SerpAPI.
- Stream tokens to the existing chat. The card payload arrives as a structured event beside the prose, so `formatTravelResponse` can keep rendering flights, hotels, and places.

**Memory**

Two DynamoDB items, not a conversation dumped into the prompt.

- `TRIP#{id}`: origin, cities, dates, budget, pax, chosen flight, chosen hotel, days, status.
- `MSG#{trip_id}#{iso time}`: role, text, tool name, and a short tool summary. Send the last 8 messages plus the trip item, not the raw supplier JSON from three turns ago.

**Turn routing, server-side**

Port the original `NEW_DATA` / `EXISTING_DATA` check, as a tool the model calls (`get_trip`) rather than as a second hidden prompt on every keystroke. First message of a trip always searches. "Tell me more about the first hotel" reads the saved trip. "Switch the destination to Lisbon" searches again and writes a new version on the same trip id.

**API**

- `POST /api/trips` creates a trip and runs the loop.
- `POST /api/trips/{id}/messages` continues it.
- `GET /api/trips/{id}` hydrates the chat after refresh.
- Leave `/api/flights/search`, `/api/hotels/search`, and `/api/places/search` in place. The tools call them. The browser stops calling them directly once the trip endpoints work.
- `/api/chat/natural` becomes the error fallback inside the loop, not a route the UI picks.

**UI**

- Chat sends `{ trip_id, message }` and renders the stream.
- A trip id in the URL (`/?trip=` then `/trips/[id]` in Phase 2).
- Globe selection calls the same endpoint with `{ cities: [{ name, iata, lat, lng }], round_trip }` instead of an English sentence.

Exit check: plan a Phoenix–Tokyo trip, refresh, ask "which of these flights has the shorter layover?", and get an answer that names a flight already on the trip. CloudWatch shows one supplier call for the search and zero supplier calls for the follow-up. The Bedrock alarm is armed.

### Phase 2 — The itinerary is the page

The original agent ended at `recommendations` plus price clusters. Build that as data the UI can render, not as a paragraph only.

`tools/itinerary.py` takes the saved flights, hotel, places, and restaurants and writes:

- price bands (the useful half of `cluster_itinerary`: budget, mid, premium) using the real prices
- a day list from outbound morning through return evening
- each day: neighborhood, two or three places, one meal, and the walk-or-transit note between them
- a budget split: flights, hotel, food, activities, and what is left of the user's number
- a recommendation of at most 150 words that points at day numbers and result ids

Persist that on the trip item. The chat component already has `clusters` and `recommendations` on `TravelData`. Fill them from this object.

New UI, still on the existing dark layout:

- `/trips/[id]` with the days as the main column and the globe highlighting that trip's cities.
- Clicking a day recenters the globe. Clicking a city in the globe scrolls to the day.
- "Shorten day 2" is a message on the trip, which rewrites days and saves.

Export is a Markdown file in S3, linked from the trip. PDF can wait.

Exit check: the Tokyo trip has real place names on real days, the total is compared to the budget, and a follow-up edits day 2 without a new flight search.

### Phase 3 — Globe, restaurants, and the original data plane

Only after a trip renders.

- **Legs.** Two or more arcs mean two or more `search_flights` calls, one per pair, not origin-to-final-destination with the middle cities mentioned in prose.
- **Airport choice.** Send the IATA already stored on the city. When a city has more than one airport worth offering (Tokyo, London, New York, Paris), the agent asks, using a second row in `airport-cities` rather than a prompt table.
- **Restaurants.** Implement `search_restaurants` against Yelp when `YELP_API_KEY` is set, otherwise Places. Remove `food` and `restaurants` from the classifier's non-travel list, or delete the classifier from the path. The empty restaurant block in `chatbot-section.tsx` starts rendering.
- **Places categories.** Stop hardcoding `tourist_attraction`. Pass the user's interests (food, museums, outdoors, nightlife) that `GeminiTravelAgent` used to parse into `interests`.
- **Route order.** Sort a day's stops with the Google Directions API only if the key is present. Until then, order by the lat/lng already returned by Places. Do not stand up a routing service.
- **Day and night texture.** Keep it. Drive it from the destination's local hour once a trip has a city, so a Tokyo trip looks like Tokyo's clock rather than the laptop's.

Exit check: Phoenix → London → Rome builds two flight searches, meals show up on the days, and the globe arcs match the saved legs.

### Phase 4 — Accounts, then stop

- Cognito. Replace `hackathon_user`. Trip items get an `owner` attribute. `GET /api/trips` lists that owner's trips.
- A preference item: home airport, budget default, pace, dietary limits. The system prompt receives it. This is the README line about the agent learning preferences, in the only form that fits the grant.
- Sharing a trip is a second attribute, `editors: [sub]`, on the same item. That is the collaboration feature. It is not a presence channel and it is not a mobile app.

Exit check: two accounts cannot read each other's trips, and a home airport of PHX is assumed when the user names only a destination.

## What not to build in this pass

| Idea | Why it waits |
| --- | --- |
| Restoring `mcp-servers/` and `MCPManager` | Six Node processes to supervise, mock data mixed with live data, and a Python client that only existed to HTTP them. The tool functions belong in the API process. |
| A new keyword taxonomy | The model routes. The current word lists misroute food, weather-at-the-destination, and "what is". |
| Booking, payments, reservations | `book_activity` and `make_reservation` were stubs. They need supplier contracts and a payments story, not more UI. |
| Fine-tuning or a knowledge base | The failure mode is ungrounded prose and no memory, which tools and DynamoDB fix. A vector index of blog posts would make the ungrounded answers longer. |
| RDS, a graph database, or OpenSearch | Trips are documents. DynamoDB matches the access pattern (get trip, list mine, cache by key). |
| React Native or a second frontend | `/trips/[id]` on the current Next app covers "on the go" for a beta. |
| Moving off SerpAPI entirely | Amadeus in front of it is enough. Replacing hotel search is a supplier project of its own. |
| Rewriting the shadcn trees | `components/ui` and `components/home/ui` are unused weight. Ignore them until a phase needs a component. |

## First week, in order

1. Phase 0 in this repo: dates, response models, budget, API base URL, `.env.example`.
2. An AWS account checklist before any resource exists: Bedrock model access on in one region, a budget alarm at $50, $150, and $300, and an IAM user for the API with `bedrock:InvokeModel` plus the two DynamoDB tables. No Administrator policy on the app.
3. Phase 1 behind `POST /api/trips`, with the cache in front of SerpAPI, deployed to App Runner only after a trip survives refresh locally against DynamoDB.
4. Phase 2's day list on that same trip.
5. Re-read the Bedrock spend before Phase 3. If the alarm at $80 has already fired, stay on Nova Lite for the itinerary prose and do not add Directions or Yelp until the cache hit rate is visible in the logs.

## Definition of a revamped GlobeTrail

- The model calls tools, and the sentences it shows the user are backed by tool results stored on the trip.
- A follow-up does not repeat a paid search.
- Dates and budgets survive from the sentence to the cards.
- Restaurants, clusters, and recommendations are populated, because the UI and the original agent already agreed on that shape.
- The monthly AWS bill is App Runner, DynamoDB, logs, and tokens, and the $350 grant is not funding a network appliance.
