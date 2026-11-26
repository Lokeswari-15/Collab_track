# CollabTrack – Real-Time Collaborative Project Management System

CollabTrack is a web-based project management and issue tracking application that enables teams to collaborate, manage tasks, assign responsibilities, and monitor project progress through real-time updates.

## Features

- User registration and secure login
- Project creation and team member management
- Task creation, assignment, and priority management
- Task status tracking using a Kanban-style board
- Real-time task updates using WebSockets
- Task comments and team collaboration
- Project activity history

## Technology Stack

- **Frontend:** HTML, CSS, JavaScript
- **Backend:** Python, Flask
- **Database:** SQLite, Flask-SQLAlchemy
- **Real-Time Communication:** Flask-SocketIO
- **Authentication:** Flask-Login, Werkzeug

## Project Structure

```text
CollabTrack/
├── app.py
├── models.py
├── requirements.txt
├── templates/
├── static/
└── instance/
```

## Installation and Setup

1. Clone the repository:

   `git clone YOUR_GITHUB_REPOSITORY_URL`

2. Navigate to the project folder:

   `cd CollabTrack`

3. Create a virtual environment:

   `python -m venv venv`

4. Activate the environment (Windows):

   `venv\Scripts\activate`

5. Install dependencies:

   `pip install -r requirements.txt`

6. Run the application:

   `python app.py`

7. Open in your browser:

   `http://127.0.0.1:5000`

## Future Enhancements

- Email and in-app notifications
- Advanced task filtering and search
- Cloud deployment
- Enhanced role-based access control

## Author

Lokeswari Panchireddi
