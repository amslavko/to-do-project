# Crewsy

React/Vite frontend for the Crewsy project management app.

## Run

```bash
npm install
npm run dev
```

The API client is in `src/api/client.js` and follows the provided `/api/v1` REST contract. Replace the mock data usage in the pages with the API client when the backend is available.

## Structure

- `src/App.jsx` — application composition
- `src/components/` — reusable UI sections
- `src/pages/` — main screens
- `src/api/` — API client and local mock data
- `src/styles/` — global styles
