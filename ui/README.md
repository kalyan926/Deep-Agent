# React + TypeScript + Vite UI for AI Agent

This is the frontend application for the AI Agent streaming interface.

## Quick Start

```bash
# Install dependencies
npm install

# Run development server
npm run dev

# Build for production
npm run build

# Preview production build
npm run preview
```

## Project Structure

```
src/
├── components/
│   ├── AgentDashboard.tsx    # Main dashboard component
│   ├── AgentDashboard.css    # Dashboard styles
│   ├── StepCard.tsx          # Individual step display
│   └── StepCard.css          # Step card styles
├── api.ts                     # API client for SSE streaming
├── types.ts                   # TypeScript type definitions
├── App.tsx                    # Root component
├── main.tsx                   # Entry point
└── index.css                  # Global styles
```

## Component Overview

### AgentDashboard

The main component that:

- Accepts user task input
- Manages streaming connection to backend
- Displays all agent steps in real-time
- Handles errors and loading states

### StepCard

Displays individual steps with:

- Visual badges for model vs tool steps
- Formatted tool call information
- Syntax-highlighted JSON arguments
- Smooth slide-in animations

## API Integration

The frontend connects to the FastAPI backend at `http://localhost:8000` via a proxy configured in `vite.config.ts`. All requests to `/api/*` are automatically forwarded to the backend.

## Styling

The UI uses:

- CSS3 gradients and animations
- Dark theme with glassmorphism effects
- Responsive design principles
- Smooth transitions and micro-interactions

## Development

The project uses:

- **Vite** for fast development and hot module replacement
- **TypeScript** for type safety
- **React 18** with functional components and hooks
- **CSS Modules** for component-scoped styling
