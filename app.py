"""
Flask server for generating optimized timetables using ChatGPT.
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
from openai import OpenAI
from dotenv import load_dotenv
import os
import json

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app)

# Lazy initialization of OpenAI client
_client = None

def get_openai_client():
    """Get or create OpenAI client with lazy initialization."""
    global _client
    if _client is None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY environment variable is not set. Please create a .env file with your API key.")
        _client = OpenAI(api_key=api_key)
    return _client


def create_timetable_prompt(subjects: list, teachers: list, subjects_per_day: int, user_query: str) -> str:
    """
    Create a detailed prompt for ChatGPT to generate an optimized timetable.
    """
    prompt = f"""You are an expert school timetable scheduler. Your task is to create an optimized weekly timetable (Monday to Saturday) based on the provided data and constraints.

## Input Data:

### Subjects for the class:
{json.dumps(subjects, indent=2)}

### Teachers and the subjects they teach:
{json.dumps(teachers, indent=2)}

### Number of subjects/periods per day: {subjects_per_day}

### User Query and Constraints:
{user_query}

## Your Task:
1. Create a complete timetable from Monday to Saturday.
2. Each day must have exactly {subjects_per_day} periods/subjects.
3. Strictly follow ALL constraints mentioned in the user query.
4. Ensure no teacher has conflicting schedules (teaching two subjects at the same time).
5. Try to distribute subjects evenly across the week.
6. Optimize for student learning (avoid same subject consecutively unless specified).

## Response Format:
You MUST respond with a valid JSON object in exactly this format:

If successful:
{{
    "success": true,
    "timetable": {{
        "Monday": [
            {{"period": 1, "subject": "Subject Name", "teacher": "Teacher Name"}},
            {{"period": 2, "subject": "Subject Name", "teacher": "Teacher Name"}},
            ...
        ],
        "Tuesday": [...],
        "Wednesday": [...],
        "Thursday": [...],
        "Friday": [...],
        "Saturday": [...]
    }},
    "notes": "Any important notes about the timetable"
}}

If constraints cannot be satisfied:
{{
    "success": false,
    "error": "Detailed explanation of why the constraints cannot be met",
    "conflicting_constraints": ["List of specific constraints that conflict"]
}}

IMPORTANT: 
- Respond ONLY with the JSON object, no additional text.
- Ensure all subjects from the input list are scheduled appropriately.
- Each teacher can only teach their assigned subjects.
- Validate all constraints before generating the timetable.
"""
    return prompt


def validate_input(data: dict) -> tuple[bool, str]:
    """
    Validate the input data structure.
    """
    required_fields = ["subjects", "teachers", "subjects_per_day", "user_query"]
    
    for field in required_fields:
        if field not in data:
            return False, f"Missing required field: {field}"
    
    if not isinstance(data["subjects"], list) or len(data["subjects"]) == 0:
        return False, "subjects must be a non-empty list"
    
    if not isinstance(data["teachers"], list) or len(data["teachers"]) == 0:
        return False, "teachers must be a non-empty list"
    
    if not isinstance(data["subjects_per_day"], int) or data["subjects_per_day"] <= 0:
        return False, "subjects_per_day must be a positive integer"
    
    if not isinstance(data["user_query"], str) or len(data["user_query"].strip()) == 0:
        return False, "user_query must be a non-empty string"
    
    # Validate teacher structure
    for teacher in data["teachers"]:
        if not isinstance(teacher, dict):
            return False, "Each teacher must be an object with 'name' and 'subjects' fields"
        if "name" not in teacher or "subjects" not in teacher:
            return False, "Each teacher must have 'name' and 'subjects' fields"
        if not isinstance(teacher["subjects"], list):
            return False, "Teacher subjects must be a list"
    
    return True, ""


def generate_timetable_with_llm(subjects: list, teachers: list, subjects_per_day: int, user_query: str) -> dict:
    """
    Use ChatGPT to generate an optimized timetable.
    """
    prompt = create_timetable_prompt(subjects, teachers, subjects_per_day, user_query)
    
    try:
        client = get_openai_client()
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert school timetable scheduler. Always respond with valid JSON only."
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.3,  # Lower temperature for more consistent output
            response_format={"type": "json_object"}  # Ensure JSON response
        )
        
        result_text = response.choices[0].message.content
        result = json.loads(result_text)
        return result
        
    except json.JSONDecodeError as e:
        return {
            "success": False,
            "error": f"Failed to parse LLM response as JSON: {str(e)}",
            "conflicting_constraints": []
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"LLM API error: {str(e)}",
            "conflicting_constraints": []
        }


@app.route("/generate-timetable", methods=["POST"])
def generate_timetable():
    """
    Endpoint to generate an optimized timetable.
    
    Expected JSON body:
    {
        "subjects": ["Math", "Science", "English", ...],
        "teachers": [
            {"name": "Mr. Smith", "subjects": ["Math", "Science"]},
            {"name": "Ms. Johnson", "subjects": ["English", "History"]},
            ...
        ],
        "subjects_per_day": 6,
        "user_query": "Constraints and details about the timetable requirements..."
    }
    
    Returns:
    - On success: timetable for Monday to Saturday in structured JSON
    - On failure: error message explaining why constraints couldn't be met
    """
    try:
        # Check if request has JSON data
        if not request.is_json:
            return jsonify({
                "success": False,
                "error": "Request must be JSON",
                "conflicting_constraints": []
            }), 400
        
        data = request.get_json()
        
        # Validate input
        is_valid, error_message = validate_input(data)
        if not is_valid:
            return jsonify({
                "success": False,
                "error": error_message,
                "conflicting_constraints": []
            }), 400
        
        # Extract data
        subjects = data["subjects"]
        teachers = data["teachers"]
        subjects_per_day = data["subjects_per_day"]
        user_query = data["user_query"]
        
        # Generate timetable using LLM
        result = generate_timetable_with_llm(subjects, teachers, subjects_per_day, user_query)
        
        # Return appropriate status code based on success
        if result.get("success", False):
            return jsonify(result), 200
        else:
            return jsonify(result), 422  # Unprocessable Entity - constraints couldn't be satisfied
            
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"Server error: {str(e)}",
            "conflicting_constraints": []
        }), 500


def create_bulk_timetable_prompt(subjects, teachers, subjects_per_day, user_query, teacher_bookings, class_label):
    """
    Create a prompt that includes teacher availability constraints from previously generated sections.
    teacher_bookings = { "Teacher Name": { "Monday": [1, 3], "Tuesday": [2] } }
    """
    availability_constraints = ""
    if teacher_bookings:
        lines = []
        for teacher_name, day_periods in teacher_bookings.items():
            for day, periods in day_periods.items():
                period_str = ", ".join(str(p) for p in sorted(periods))
                lines.append(f"  - {teacher_name} is UNAVAILABLE on {day} at period(s): {period_str}")
        if lines:
            availability_constraints = f"""
### CRITICAL — Teacher Availability Constraints (from already-generated classes):
The following teachers are already booked in other classes at these slots. You MUST NOT assign them to these periods. Pick a DIFFERENT teacher who can teach the same subject, or rearrange.
{chr(10).join(lines)}
"""

    prompt = f"""You are an expert school timetable scheduler. Create an optimized weekly timetable (Monday to Saturday) for **{class_label}**.

## Input Data:

### Subjects for this class:
{json.dumps(subjects, indent=2)}

### Teachers and the subjects they teach:
{json.dumps(teachers, indent=2)}

### Number of periods per day: {subjects_per_day}

### User Query and Constraints:
{user_query}
{availability_constraints}
## Your Task:
1. Create a complete timetable from Monday to Saturday.
2. Each day must have exactly {subjects_per_day} periods.
3. Strictly follow ALL constraints, ESPECIALLY the teacher availability constraints above.
4. Ensure no teacher has conflicting schedules.
5. Distribute subjects evenly across the week.
6. Optimize for student learning.

## Response Format:
Respond with ONLY a valid JSON object:

If successful:
{{
    "success": true,
    "timetable": {{
        "Monday": [
            {{"period": 1, "subject": "Subject Name", "teacher": "Teacher Name"}},
            ...
        ],
        "Tuesday": [...], "Wednesday": [...], "Thursday": [...], "Friday": [...], "Saturday": [...]
    }},
    "notes": "Any important notes"
}}

If constraints cannot be satisfied:
{{
    "success": false,
    "error": "Detailed explanation",
    "conflicting_constraints": ["List of conflicts"]
}}
"""
    return prompt


def update_teacher_bookings(bookings, timetable):
    """After generating a section's timetable, record which teachers are booked where."""
    if not timetable:
        return bookings
    for day_name, periods in timetable.items():
        for period in periods:
            teacher = period.get("teacher", "")
            period_num = period.get("period", 0)
            if teacher and period_num:
                if teacher not in bookings:
                    bookings[teacher] = {}
                if day_name not in bookings[teacher]:
                    bookings[teacher][day_name] = []
                if period_num not in bookings[teacher][day_name]:
                    bookings[teacher][day_name].append(period_num)
    return bookings


@app.route("/generate-timetable-bulk", methods=["POST"])
def generate_timetable_bulk():
    """
    Bulk endpoint: generate timetables for multiple sections sequentially,
    tracking teacher bookings across sections.

    Expected JSON body:
    {
        "sections": [
            {
                "sectionId": "uuid",
                "className": "Class 7",
                "sectionName": "A",
                "subjects": ["Math", ...],
                "teachers": [{"name": "...", "subjects": ["..."]}],
                "subjects_per_day": 6
            }, ...
        ],
        "user_query": "Global constraints..."
    }
    """
    try:
        if not request.is_json:
            return jsonify({"success": False, "error": "Request must be JSON"}), 400

        data = request.get_json()
        sections = data.get("sections", [])
        user_query = data.get("user_query", "Create optimized timetables.")

        if not sections:
            return jsonify({"success": False, "error": "No sections provided"}), 400

        results = []
        teacher_bookings = {}  # Accumulated across sections

        for section in sections:
            section_id = section.get("sectionId", "unknown")
            class_name = section.get("className", "Unknown")
            section_name = section.get("sectionName", "?")
            subjects = section.get("subjects", [])
            teachers = section.get("teachers", [])
            subjects_per_day = section.get("subjects_per_day", 6)
            class_label = f"{class_name} - Section {section_name}"

            # Skip sections with no data
            if not subjects or not teachers:
                results.append({
                    "sectionId": section_id,
                    "className": class_name,
                    "sectionName": section_name,
                    "success": False,
                    "error": "No subjects or teachers configured for this section."
                })
                continue

            try:
                prompt = create_bulk_timetable_prompt(
                    subjects, teachers, subjects_per_day, user_query,
                    teacher_bookings, class_label
                )

                client = get_openai_client()
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=[
                        {"role": "system", "content": "You are an expert school timetable scheduler. Always respond with valid JSON only."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.3,
                    response_format={"type": "json_object"}
                )

                result_text = response.choices[0].message.content
                result = json.loads(result_text)

                if result.get("success", False):
                    timetable = result.get("timetable", {})
                    teacher_bookings = update_teacher_bookings(teacher_bookings, timetable)
                    results.append({
                        "sectionId": section_id,
                        "className": class_name,
                        "sectionName": section_name,
                        "success": True,
                        "timetable": timetable,
                        "notes": result.get("notes", "")
                    })
                else:
                    results.append({
                        "sectionId": section_id,
                        "className": class_name,
                        "sectionName": section_name,
                        "success": False,
                        "error": result.get("error", "LLM could not generate timetable."),
                        "conflicting_constraints": result.get("conflicting_constraints", [])
                    })

            except Exception as e:
                results.append({
                    "sectionId": section_id,
                    "className": class_name,
                    "sectionName": section_name,
                    "success": False,
                    "error": f"LLM error: {str(e)}"
                })

        success_count = sum(1 for r in results if r.get("success"))
        return jsonify({
            "success": success_count > 0,
            "totalSections": len(results),
            "successCount": success_count,
            "failedCount": len(results) - success_count,
            "results": results
        }), 200

    except Exception as e:
        return jsonify({"success": False, "error": f"Server error: {str(e)}"}), 500


@app.route("/health", methods=["GET"])
def health_check():
    """Health check endpoint."""
    return jsonify({"status": "healthy", "service": "timetable-generator"}), 200


if __name__ == "__main__":
    # Check for API key
    if not os.getenv("OPENAI_API_KEY"):
        print("WARNING: OPENAI_API_KEY not set. Please set it in .env file.")
    
    app.run(debug=True, host="0.0.0.0", port=5000)
