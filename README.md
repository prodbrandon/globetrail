# GlobeTrail

Globetrail is an AI-powered travel itinerary planner designed to serve as your intelligent travel agent. Leveraging advanced agentic AI, Globetrail helps you plan seamless trips, generate personalized itineraries, and discover unique destinations tailored to your preferences.

## Features

- **Agentic AI Itinerary Planning:** Automatically generates custom travel plans based on your interests, budget, and time constraints.
- **End-to-End Trip Planning:** Handles destinations, activities, accommodations, transport, and more.
- **Personalized Suggestions:** Recommends hidden gems and must-see spots agent-driven API integrations.
- **Modern Web UI:** Built with Next.js and TypeScript for a responsive and interactive experience.
- **Extensible Backend:** Python-powered backend for integrating APIs and advanced AI tasks.

 ## Inspiration

As avid travelers and technologists, we noticed how overwhelming trip planning can be. From sifting through endless blogs to piecing together accommodation, transport, and activities, the process is both time-consuming and fragmented. Most travel platforms offer generic recommendations, missing the context of *who* you are and *how* you like to travel. We wanted to change that by building an AI-powered agent that acts as your personal travel assistant—making itinerary planning as seamless and personalized as possible.


## How we built it

We used a modern, scalable stack:
- **Frontend:** Next.js and React for a dynamic, responsive UI. TypeScript for type safety.
- **Backend:** Python for agentic AI logic via Gemini, itinerary generation, and third-party API integrations.
- **AI and APIs:** Integrates with travel data APIs and leverages LLMs for personalized suggestions.


### What's next for Globetrail

The running app is the globe and the search chat. The original agent (itineraries, conversation memory, restaurants, price clusters) was removed in the REST rewrite. The revamp puts that agent back as one tool-using model, on a stack that fits a $350 AWS credit grant.

- [Codebase index](docs/CODEBASE_INDEX.md) — what each file does, which endpoints are live, and what the deleted agent actually did.
- [Revamp plan](docs/REVAMP.md) — build order, starting with date and response-model fixes, then Bedrock, then the itinerary page.

Later, after that plan:

- Add real-time collaboration for group trip planning.
- Integrate booking capabilities directly into the platform.
- Expand the agent’s knowledge with user feedback and preferences over time.
- Launch a mobile companion app for on-the-go trip management.

## Project Structure

```
.
├── app/            # Main Next.js application
├── backend/        # Backend Logic (AI/agent logic, API integrations)
├── components/     # React/Next.js UI components
├── hooks/          # React hooks
├── lib/            # Utility code and libraries
├── public/         # Static assets
├── styles/         # CSS/SCSS styling
├── types/          # TypeScript types
├── API_test.py     # Backend API and AI logic test file (Python)
├── components.json
├── next.config.mjs
├── package.json
├── tsconfig.json
└── ...
```


## The Team behind GlobeTrail

Built and designed by:
- Brandon Lim
- Saahir Khan
- Sahil Pai
- Sourish Tiwari

---

> **Globetrail – Your AI-powered travel companion.**
