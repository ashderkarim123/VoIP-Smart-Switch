# Admin UI - Intelligent Call Routing Switch

This is a Next.js-based admin interface for managing carriers, viewing metrics, and configuring routing rules.

## Features (Placeholder Implementation)

- ✅ Carrier list and management
- ✅ Real-time metrics display
- ✅ Enable/disable carriers
- ✅ Adjust carrier priorities
- ✅ View circuit breaker status
- ✅ System health dashboard
- ⏳ User authentication (JWT)
- ⏳ Routing override management
- ⏳ Audit log viewer

## Development

```bash
# Install dependencies
npm install

# Run development server
npm run dev

# Build for production
npm run build

# Start production server
npm start
```

## Environment Variables

Create `.env.local`:

```
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WORKER_URL=http://localhost:8001
```

## API Integration

The UI connects to:
- Admin API: `http://localhost:8000/api/v1`
- Scoring Worker: `http://localhost:8001`

## Production Deployment

1. Build Docker image:
   ```bash
   docker build -t routing-switch/admin-ui:1.0.0 .
   ```

2. Deploy with Helm:
   ```bash
   helm upgrade --install routing-switch ./k8s/helm/routing-switch \
     --set adminUI.enabled=true
   ```

## Screenshots

(To be added after UI implementation)

## Technology Stack

- Next.js 14
- React 18
- TypeScript
- Tailwind CSS
- Recharts (for metrics visualization)
- Headless UI (for components)

## File Structure

```
admin-ui/
├── pages/          # Next.js pages
├── components/     # Reusable components
├── lib/           # API clients and utilities
├── styles/        # CSS and Tailwind config
└── public/        # Static assets
```

## Notes

This is a basic placeholder implementation. For production:

1. Implement full React/Next.js UI
2. Add authentication (JWT/OAuth)
3. Add real-time updates (WebSocket/SSE)
4. Add form validation
5. Add error handling
6. Add unit tests
7. Add E2E tests
