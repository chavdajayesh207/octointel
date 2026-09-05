# OctoIntel - Backend Server

## Quick Start

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Start the backend server:**
```bash
python app.py
```

The server will start at `http://localhost:5000`

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/add_news` | Add a single news article |
| GET | `/api/get_news` | Get all news (optional: `?cat=category`) |
| GET | `/api/cleanup` | Manually trigger 7-day cleanup |
| POST | `/api/ai_summary` | Get AI summary of content |
| POST | `/api/batch_add_news` | Add multiple articles at once |
| GET | `/api/news_count` | Get total article count |
| GET | `/api/health` | Health check |

## Testing the API

### Add news:
```bash
curl -X POST http://localhost:5000/api/add_news \
  -H "Content-Type: application/json" \
  -d '{"title":"Test Article","description":"Test description","source":"TestSource","category":"Technology"}'
```

### Get news:
```bash
curl http://localhost:5000/api/get_news
```

### Get AI summary:
```bash
curl -X POST http://localhost:5000/api/ai_summary \
  -H "Content-Type: application/json" \
  -d '{"content":"Your article content here","title":"Article Title"}'
```

### Trigger cleanup:
```bash
curl http://localhost:5000/api/cleanup
```

## Database

- SQLite file: `octointel.db`
- Auto-cleanup: Articles older than 7 days are deleted on each request
- Table: `news` with columns: id, title, content, description, source, url, image, category, created_at

## AI Integration

The AI summary uses your OpenAI API key (configured in app.py or via environment variable `OPENAI_API_KEY`).

You can easily swap the AI provider by modifying `routes/ai.py` - just replace the `get_openai_client()` function with your preferred AI provider.
