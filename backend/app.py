from flask import Flask, request, jsonify
from flask_cors import CORS
import google.generativeai as genai
import os
from dotenv import load_dotenv
from uuid import uuid4

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app, resources={r"/api/*": {"origins": "*"}})  # explicit for debugging

# Configure Gemini
GOOGLE_API_KEY = os.getenv('GOOGLE_API_KEY')
genai.configure(api_key=GOOGLE_API_KEY)
model = genai.GenerativeModel('gemini-2.0-flash')

def verify_task_with_ai(task_details, response_details):
    # ... your existing prompt & call ...
    try:
        prompt = f"""
You are an expert code and task evaluator for a workplace task management system. Your job is to strictly and objectively assess whether the employee's submission fully and correctly completes the assigned task, based on the requirements provided by the manager.

--- TASK DETAILS ---
{task_details}

--- EMPLOYEE SUBMISSION ---
{response_details}

Please follow these steps:
1. Carefully read the task details and understand all requirements, constraints, and instructions.
2. Analyze the employee's submission to determine:
   - Is the submission directly relevant to the task?
   - Does it provide a complete and correct solution?
   - Are all requirements, instructions, and constraints from the task fully satisfied?
   - Is the code (if any) correct, functional, and appropriate for the task?
   - Are there any missing, incorrect, or incomplete parts?
3. Be strict: Only mark as 'completed' if the submission is fully correct and meets every requirement.

Based on your analysis, return ONLY ONE of these status words (no explanation, no extra text):
- 'completed': The submission is fully correct, complete, and meets all requirements.
- 'not_completed': The submission is missing, incorrect, or does not meet the requirements at all.

IMPORTANT:
- Do NOT include any explanation, comments, or extra words.
- Only return one of the status words above, in lowercase.
- Base your decision strictly on the employee's submission and the task requirements.
"""
 
        response = model.generate_content(prompt)
        ai_decision = response.text.strip().lower()
        if ai_decision == 'completed':
            return 'completed'
        elif ai_decision == 'not_completed':
            return 'not_completed'
        else:
            return 'not_completed'
    except Exception as e:
        print(f"Error in AI verification: {str(e)}")
        return 'error'

@app.route('/api/verify-task', methods=['POST'])
def verify_task():
    try:
        data = request.json
        task_details = data.get('taskDetails')
        response_details = data.get('responseDetails')
        employee = data.get('employee')
        task_id = data.get('taskId')  # optional, preferred if frontend sends it

        if not task_details or not response_details:
            return jsonify({'status': 'error', 'message': 'Missing required fields'}), 400

        # Verify the task using AI
        verification_status = verify_task_with_ai(task_details, response_details)

        # Persist the verification result into TASKS
        updated_task = None
        if task_id:
            # Prefer matching by id if client supplied it
            for t in TASKS:
                if t.get('id') == task_id:
                    t['backendStatus'] = verification_status
                    t['submission'] = response_details
                    updated_task = t
                    break
        else:
            # Fallback: match by title and assignedTo (employee). Not ideal but works.
            for t in TASKS:
                if t.get('title') == task_details and t.get('assignedTo') == employee:
                    t['backendStatus'] = verification_status
                    t['submission'] = response_details
                    updated_task = t
                    break

        # Return verification result and optionally the updated task
        return jsonify({
            'status': 'success',
            'taskStatus': verification_status,
            'task': updated_task
        })

    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

# In-memory task storage
TASKS = []

@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    return jsonify({'tasks': TASKS})

@app.route('/api/tasks', methods=['POST'])
def add_task():
    data = request.json
    required = ['title', 'assignedTo', 'description', 'date', 'status']
    if not all(k in data for k in required):
        return jsonify({'status': 'error', 'message': 'Missing fields'}), 400

    new_task = {
        'id': str(uuid4()),
        'title': data['title'],
        'assignedTo': data['assignedTo'],
        'description': data['description'],
        'date': data['date'],
        'status': data['status'],
        'submission': data.get('submission', ''),
        'backendStatus': data.get('backendStatus', '')
    }
    TASKS.append(new_task)
    return jsonify({'status': 'success', 'task': new_task}), 201

if __name__ == '__main__':
    app.run(debug=True, port=5000)