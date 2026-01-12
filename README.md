# Timetable Generator API

A Flask server that uses ChatGPT to generate optimized school timetables based on subjects, teachers, and constraints.

## Setup

1. **Create and activate virtual environment** (if not already done):
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Linux/Mac
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure OpenAI API Key**:
   ```bash
   cp .env.example .env
   # Edit .env and add your OpenAI API key
   ```

4. **Run the server**:
   ```bash
   python app.py
   ```

## API Endpoint

### POST `/generate-timetable`

Generates an optimized weekly timetable (Monday to Saturday).

#### Request Body

```json
{
    "subjects": ["Mathematics", "Science", "English", "Hindi", "Social Studies", "Computer Science"],
    "teachers": [
        {"name": "Mr. Sharma", "subjects": ["Mathematics", "Computer Science"]},
        {"name": "Ms. Patel", "subjects": ["Science"]},
        {"name": "Mr. Kumar", "subjects": ["English", "Hindi"]},
        {"name": "Mrs. Singh", "subjects": ["Social Studies"]}
    ],
    "subjects_per_day": 6,
    "user_query": "Create a timetable with the following constraints: 1) Mathematics should be in the first 3 periods, 2) No subject should repeat on the same day, 3) Science should be after lunch (period 4 onwards), 4) Computer Science only on Wednesday and Friday"
}
```

#### Successful Response (200)

```json
{
    "success": true,
    "timetable": {
        "Monday": [
            {"period": 1, "subject": "Mathematics", "teacher": "Mr. Sharma"},
            {"period": 2, "subject": "English", "teacher": "Mr. Kumar"},
            ...
        ],
        "Tuesday": [...],
        "Wednesday": [...],
        "Thursday": [...],
        "Friday": [...],
        "Saturday": [...]
    },
    "notes": "Timetable generated successfully following all constraints"
}
```

#### Error Response (422)

```json
{
    "success": false,
    "error": "Unable to schedule Computer Science only on Wednesday and Friday while maintaining 6 subjects per day without repetition",
    "conflicting_constraints": [
        "Computer Science only on Wednesday and Friday",
        "No subject should repeat on the same day"
    ]
}
```

## Health Check

```bash
curl http://localhost:5000/health
```

## Testing with cURL

```bash
curl -X POST http://localhost:5000/generate-timetable \
  -H "Content-Type: application/json" \
  -d '{
    "subjects": ["Math", "Science", "English", "History", "Art", "PE"],
    "teachers": [
      {"name": "Mr. Smith", "subjects": ["Math", "Science"]},
      {"name": "Ms. Johnson", "subjects": ["English", "History"]},
      {"name": "Mr. Brown", "subjects": ["Art", "PE"]}
    ],
    "subjects_per_day": 6,
    "user_query": "Create a balanced timetable. Math should be in morning slots. PE should not be right after lunch."
  }'
```
