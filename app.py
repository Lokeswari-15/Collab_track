from flask_socketio import SocketIO, join_room
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import (
    LoginManager,
    login_user,
    logout_user,
    login_required,
    current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from models import (
    db, User, Project, Task, ProjectMember, TaskComment, Activity
)
import os
load_dotenv()

# Initialize Flask application
app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY",
    "collabtrack-development-key"
)
database_url = os.getenv("DATABASE_URL", "sqlite:///collabtrack.db")

if database_url.startswith("postgresql://"):
    database_url = database_url.replace(
        "postgresql://",
        "postgresql+psycopg2://",
        1
    )
app.config["SQLALCHEMY_DATABASE_URI"] = database_url
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

# Initialize database
db.init_app(app)

# Initialize SocketIO
socketio = SocketIO(app, async_mode="threading")

# Initialize login manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# Record project activity
def record_activity(project_id, action):
    activity = Activity(
        project_id=project_id,
        user_id=current_user.id,
        action=action
    )
    db.session.add(activity)

# Home route
@app.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))

# User registration
@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or not password:
            flash("Please fill in all fields.")
            return redirect(url_for("register"))
        if User.query.filter_by(email=email).first():
            flash("Email already registered.")
            return redirect(url_for("register"))
        user = User(
            name=name,
            email=email,
            password=generate_password_hash(password)
        )
        db.session.add(user)
        db.session.commit()
        flash("Registration successful! Please log in.")
        return redirect(url_for("login"))
    return render_template("register.html")

# User login
@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.")
    return render_template("login.html")

# Dashboard
@app.route("/dashboard")
@login_required
def dashboard():
    projects = Project.query.join(
        ProjectMember,
        Project.id == ProjectMember.project_id
    ).filter(
        ProjectMember.user_id == current_user.id
    ).all()
    return render_template(
        "dashboard.html",
        user=current_user,
        projects=projects
    )

# Create a new project
@app.route("/create_project", methods=["POST"])
@login_required
def create_project():
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    if not name:
        flash("Project name is required.")
        return redirect(url_for("dashboard"))
    project = Project(
        name=name,
        description=description,
        owner_id=current_user.id
    )
    db.session.add(project)
    db.session.flush()
    member = ProjectMember(
        project_id=project.id,
        user_id=current_user.id,
        role="Owner"
    )
    db.session.add(member)
    db.session.commit()
    flash("Project created successfully!")
    return redirect(url_for("dashboard"))

# Open project workspace
@app.route("/project/<int:project_id>")
@login_required
def project_details(project_id):
    member = ProjectMember.query.filter_by(
        project_id=project_id,
        user_id=current_user.id
    ).first()
    if not member:
        return "You are not authorized to view this project.", 403
    project = db.session.get(Project, project_id)
    if not project:
        return "Project not found.", 404
    tasks = Task.query.filter_by(
        project_id=project_id
    ).all()

    # Retrieve task comments
    task_comments = {}
    for task in tasks:
        task_comments[task.id] = TaskComment.query.filter_by(
            task_id=task.id
        ).order_by(TaskComment.created_at.asc()).all()

    # Retrieve comment authors
    comment_users = {}
    for comments in task_comments.values():
        for comment in comments:
            comment_users[comment.user_id] = db.session.get(
                User, comment.user_id
            )

    # Retrieve project members
    members = ProjectMember.query.filter_by(
        project_id=project_id
    ).all()
    team_members = [
        db.session.get(User, member.user_id)
        for member in members
    ]

    # Retrieve project activities
    activities = Activity.query.filter_by(
        project_id=project_id
    ).order_by(Activity.created_at.desc()).all()

    # Retrieve activity authors
    activity_users = {}
    for activity in activities:
        activity_users[activity.user_id] = db.session.get(
            User, activity.user_id
        )
    return render_template(
        "project.html",
        project=project,
        tasks=tasks,
        team_members=team_members,
        task_comments=task_comments,
        comment_users=comment_users,
        activities=activities,
        activity_users=activity_users
    )

# Add a project member
@app.route("/project/<int:project_id>/add_member", methods=["POST"])
@login_required
def add_member(project_id):
    owner = ProjectMember.query.filter_by(
        project_id=project_id,
        user_id=current_user.id,
        role="Owner"
    ).first()
    if not owner:
        return "Only the project owner can add members.", 403
    email = request.form.get("email", "").strip().lower()
    if not email:
        flash("Please enter an email address.")
        return redirect(url_for("project_details", project_id=project_id))
    user = User.query.filter_by(email=email).first()
    if not user:
        flash("No registered user found with this email.")
        return redirect(url_for("project_details", project_id=project_id))
    existing_member = ProjectMember.query.filter_by(
        project_id=project_id,
        user_id=user.id
    ).first()
    if existing_member:
        flash("This user is already a project member.")
        return redirect(url_for("project_details", project_id=project_id))
    new_member = ProjectMember(
        project_id=project_id,
        user_id=user.id,
        role="Member"
    )
    db.session.add(new_member)
    record_activity(
        project_id,
        f"Added {user.name} to the project"
    )
    db.session.commit()
    flash(f"{user.name} added to the project successfully!")
    return redirect(url_for("project_details", project_id=project_id))

# Create a new task
@app.route("/project/<int:project_id>/create_task", methods=["POST"])
@login_required
def create_task(project_id):
    member = ProjectMember.query.filter_by(
        project_id=project_id,
        user_id=current_user.id
    ).first()
    if not member:
        return "You are not authorized to create tasks.", 403
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    priority = request.form.get("priority", "Medium")
    assigned_to = request.form.get("assigned_to")
    if not title:
        flash("Task title is required.")
        return redirect(url_for("project_details", project_id=project_id))
    if priority not in ["Low", "Medium", "High"]:
        priority = "Medium"
    if assigned_to:
        try:
            assigned_to = int(assigned_to)
        except ValueError:
            flash("Invalid team member selected.")
            return redirect(url_for("project_details", project_id=project_id))
        assigned_member = ProjectMember.query.filter_by(
            project_id=project_id,
            user_id=assigned_to
        ).first()
        if not assigned_member:
            flash("Selected user is not a member of this project.")
            return redirect(url_for("project_details", project_id=project_id))
    else:
        assigned_to = None
    task = Task(
        title=title,
        description=description,
        priority=priority,
        status="To Do",
        project_id=project_id,
        assigned_to=assigned_to
    )
    db.session.add(task)
    record_activity(
        project_id,
        f"Created task: {task.title}"
    )
    db.session.commit()
    socketio.emit(
        "task_changed",
        {"message": "A new task was created"},
        to=f"project_{project_id}"
    )
    flash("Task created successfully!")
    return redirect(url_for("project_details", project_id=project_id))

# Add a comment to a task
@app.route("/task/<int:task_id>/add_comment", methods=["POST"])
@login_required
def add_comment(task_id):
    task = db.session.get(Task, task_id)
    if not task:
        return "Task not found.", 404
    member = ProjectMember.query.filter_by(
        project_id=task.project_id,
        user_id=current_user.id
    ).first()
    if not member:
        return "You are not authorized to comment on this task.", 403
    content = request.form.get("content", "").strip()
    if not content:
        flash("Comment cannot be empty.")
        return redirect(url_for("project_details", project_id=task.project_id))
    comment = TaskComment(
        task_id=task.id,
        user_id=current_user.id,
        content=content
    )
    db.session.add(comment)
    record_activity(
        task.project_id,
        f"Added a comment to task: {task.title}"
    )
    db.session.commit()
    socketio.emit(
        "task_changed",
        {"message": "A new comment was added"},
        to=f"project_{task.project_id}"
    )
    return redirect(url_for("project_details", project_id=task.project_id))

# Update task status
@app.route("/task/<int:task_id>/update_status", methods=["POST"])
@login_required
def update_task_status(task_id):
    task = db.session.get(Task, task_id)
    if not task:
        return "Task not found.", 404
    member = ProjectMember.query.filter_by(
        project_id=task.project_id,
        user_id=current_user.id
    ).first()
    if not member:
        return "You are not authorized to update this task.", 403
    new_status = request.form.get("status")
    if new_status not in ["To Do", "In Progress", "Done"]:
        flash("Invalid task status.")
        return redirect(url_for("project_details", project_id=task.project_id))
    old_status = task.status
    task.status = new_status
    if old_status != new_status:
        record_activity(
            task.project_id,
            f"Changed task '{task.title}' status to {new_status}"
        )
    db.session.commit()
    socketio.emit(
        "task_changed",
        {"message": "Task status was updated"},
        to=f"project_{task.project_id}"
    )
    flash("Task status updated!")
    return redirect(url_for("project_details", project_id=task.project_id))

# User logout
@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))

# SocketIO: Join project room
@socketio.on("join_project")
def handle_join_project(data):
    if not current_user.is_authenticated:
        return
    project_id = data.get("project_id")
    try:
        project_id = int(project_id)
    except (TypeError, ValueError):
        return
    member = ProjectMember.query.filter_by(
        project_id=project_id,
        user_id=current_user.id
    ).first()
    if member:
        join_room(f"project_{project_id}")
# Create database tables
with app.app_context():
    os.makedirs(app.instance_path, exist_ok=True)
    db.create_all()

# Run application
if __name__ == "__main__":
    socketio.run(app, debug=True)