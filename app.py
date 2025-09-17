from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from breathing_patterns import breathing_bp
from pymongo import MongoClient
from bson.objectid import ObjectId
from datetime import datetime
import os
from dotenv import load_dotenv; load_dotenv() # Load environment variables from .env

# From TextBlob for mood sentiment (assuming it's installed: pip install textblob)
from textblob import TextBlob

# --- NEW: Import your adaptive plans blueprint ---
from adaptive_plans import adaptive_bp

app = Flask(__name__)
# Load FLASK_SECRET_KEY from .env, or generate a new one if not found (for development)
app.secret_key = os.getenv('FLASK_SECRET_KEY', os.urandom(24).hex()) # Make sure this is set to a strong, unique value!

app.register_blueprint(breathing_bp)
# --- NEW: Register the adaptive plans blueprint ---
app.register_blueprint(adaptive_bp)

# MongoDB Connection
# Consider loading MONGO_URI from .env for better flexibility
client = MongoClient(os.getenv('MONGO_URI', "mongodb://localhost:27017/"))
db = client["user_db"]
users_collection = db["users"]
profile_collection = db['profiles']
mood_entries_collection = db["mood_entries"]
workout_plans_collection = db["workout_plans"] # Define the workout_plans_collection (still needed for goal mapping plans)
# --- NEW: Collection for custom workouts (for saved workouts) ---
custom_workouts_collection = db["custom_workouts"]


@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login2', methods=['GET', 'POST'])
def login2():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        return f"Email: {email}, Password: {password}"
    return render_template('Login2.html')

@app.route('/workouts')
def workouts():
    # Pass 'name' to workouts.html if needed, from session
    user_name = session.get('user_name', 'Guest')
    return render_template('workouts.html', name=user_name)

@app.route('/workout_options')
def workout_options():
    return render_template('workout_options.html')

@app.route('/auto-classify')
def auto_classify():
    return "Auto-Classify: AI recommends a workout based on your profile."

@app.route('/video-workouts')
def video_workouts():
    return render_template('video_workouts.html')

@app.route('/custom-workout')
def custom_workout():
    return "Custom Workout: Design your own workout plan."

@app.route('/webcam-trainer')
def webcam_trainer():
    return "Webcam Trainer: Real-time form feedback via webcam."

@app.route('/meditation-options')
def meditation_options():
    return render_template('meditation-options.html')

@app.route('/guided-meditation')
def guided_meditation():
    return render_template('guided_meditation.html')

@app.route('/breathing-visualizer')
def breathing_visualizer():
    return render_template('breathing_visualizer.html')

# --- Mood Tracker Routes ---

@app.route('/track-mood', methods=['GET'])
def track_mood_form():
    if 'user_email' not in session:
        flash("Please log in to track your mood.")
        return redirect(url_for('login'))
    return render_template('mood_tracker.html')

@app.route('/save-mood', methods=['POST'])
def save_mood():
    if 'user_email' not in session:
        flash("Please log in to save your mood.")
        return redirect(url_for('login'))

    user_email = session['user_email']
    mood_rating = request.form.get('mood_rating')
    mood_notes = request.form.get('mood_notes', '')

    if not mood_rating:
        flash("Please select a mood rating.")
        return redirect(url_for('track_mood_form'))

    sentiment_score = None
    if mood_notes:
        try:
            sentiment_score = analyze_mood_sentiment(mood_notes)
            print(f"Sentiment analysis for notes '{mood_notes}': {sentiment_score}")
        except Exception as e:
            print(f"Error during sentiment analysis with TextBlob: {e}")
            sentiment_score = "N/A" # Handle cases where TextBlob fails

    mood_entry = {
        'user_email': user_email,
        'mood_rating': int(mood_rating),
        'mood_notes': mood_notes,
        'sentiment_score': sentiment_score,
        'timestamp': datetime.now()
    }

    mood_entries_collection.insert_one(mood_entry)
    flash("Your mood has been logged successfully!")
    return redirect(url_for('mood_history'))

@app.route('/mood-history', methods=['GET'])
def mood_history():
    if 'user_email' not in session:
        flash("Please log in to view your mood history.")
        return redirect(url_for('login'))

    user_email = session['user_email']
    moods = list(mood_entries_collection.find({'user_email': user_email}).sort('timestamp', -1))

    avg_mood = "N/A"
    if moods:
        total_rating = sum(m['mood_rating'] for m in moods if 'mood_rating' in m)
        if moods: # This inner check is redundant but harmless
            avg_mood = round(total_rating / len(moods), 2)

    return render_template('mood_history.html', moods=moods, avg_mood=avg_mood)

# --- LOCAL Sentiment Analysis Helper Function (using TextBlob) ---
def analyze_mood_sentiment(text):
    """
    Analyzes the sentiment of the given text using TextBlob.
    Returns 'Positive', 'Neutral', or 'Negative'.
    """
    analysis = TextBlob(text)
    if analysis.sentiment.polarity > 0:
        return "Positive"
    elif analysis.sentiment.polarity < 0:
        return "Negative"
    else:
        return "Neutral"

# --- Optional Dashboard/Statistics/Logout Routes ---

@app.route('/dashboard')
def dashboard():
    return "Dashboard Page" # You might want to make this a proper dashboard template

@app.route('/statistics')
def statistics():
    return render_template('statistics.html')

@app.route('/logout')
def logout():
    session.clear()
    flash("You have been logged out.")
    return redirect(url_for('login'))

# --- User Authentication Routes ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        user = users_collection.find_one({'email': email, 'password': password})
        if user:
            session['user_name'] = user['name']
            session['user_email'] = user['email']
            flash(f"Welcome back, {user['name']}!")
            return redirect(url_for('welcome'))
        else:
            flash("Invalid email or password. Please try again.")
            return redirect(url_for('login'))
    return render_template('login.html')

@app.route('/welcome')
def welcome():
    if 'user_name' in session:
        return render_template('welcome.html', name=session['user_name'])
    return redirect(url_for('login'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']

        if users_collection.find_one({'email': email}):
            flash('Email already registered. Please login.')
            return redirect(url_for('register'))

        users_collection.insert_one({
            'name': name,
            'email': email,
            'password': password,
            'joining_date': datetime.now()
        })
        flash('Registration successful. Please log in.')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/save_profile', methods=['POST'])
def save_profile():
    if 'user_email' not in session:
        flash("Please log in to save your profile.")
        return redirect(url_for('login'))

    data = request.form
    profile_data = {
        'email': session['user_email'],
        'height': int(data['height']),
        'weight': int(data['weight']),
        'age': int(data['age']),
        'gender': data['gender'],
        'bmi': float(data['bmi']) if data['bmi'] else None,
        'health_issues': request.form.getlist('health_issues')
    }
    profile_collection.update_one({'email': session['user_email']}, {'$set': profile_data}, upsert=True)
    flash("Your profile has been saved successfully!")
    return redirect(url_for('welcome'))

@app.route('/start_goal_mapping')
def start_goal_mapping():
    """
    Page to ask the user for their goal this month.
    """
    return render_template('goal_input.html')

@app.route('/generate_ai_plan', methods=['POST'])
def generate_ai_plan():
    """
    Receives the user's goal, generates a plan based on predefined rules,
    and saves it to MongoDB. (This is specifically for the 'AI-Powered Goal Mapping' feature)
    """
    user_goal = request.form.get('goal_description', '').lower()
    ai_generated_plan = ""

    if not user_goal:
        flash("Please provide a goal!")
        return redirect(url_for('start_goal_mapping'))

    # --- Rule-Based Plan Generation for Goal Mapping ---
    if "fat loss" in user_goal or "lose weight" in user_goal:
        ai_generated_plan = """
        **Month 1: Fat Loss Focus**

        **Week 1-2: Foundation & Cardio**
        * **Day 1 (Full Body Strength):** Squats (3x10), Push-ups (3xMax), Lunges (3x10 each leg), Plank (3x30s).
        * **Day 2 (Cardio):** 30 min brisk walk or light jog.
        * **Day 3 (Full Body Strength):** Deadlifts (3x8), Overhead Press (3x10), Rows (3x10), Burpees (3x10).
        * **Day 4 (Rest):** Active recovery - light stretching.
        * **Day 5 (Cardio):** 45 min steady-state cardio (e.g., cycling).
        * **Day 6 (Full Body Strength):** Bench Press (3x10), Goblet Squats (3x12), Russian Twists (3x20).
        * **Day 7 (Rest):** Complete rest.

        **Week 3-4: Increased Intensity & Variety**
        * **Strength workouts:** Increase reps/sets slightly or decrease rest time.
        * **Cardio:** Introduce HIIT intervals (e.g., 1 min sprint, 2 min walk for 20 min).
        * **Sample Strength Day:** Circuit training (perform exercises back-to-back with minimal rest).
            - Squat Jumps (3x12)
            - Mountain Climbers (3x30s)
            - Kettlebell Swings (3x15)
            - Push-up Variations (3xMax)
        """
    elif "muscle gain" in user_goal or "build muscle" in user_goal:
        ai_generated_plan = """
        **Month 1: Muscle Building Focus**

        **Week 1-2: Hypertrophy & Volume**
        * **Day 1 (Chest & Triceps):** Bench Press (4x8-12), Incline Dumbbell Press (3x10-15), Triceps Pushdowns (3x12-15), Overhead Triceps Extension (3x10-12).
        * **Day 2 (Back & Biceps):** Pull-ups (4xMax), Barbell Rows (3x8-12), Lat Pulldowns (3x10-15), Dumbbell Curls (3x10-15).
        * **Day 3 (Rest):** Active recovery - light stretching or foam rolling.
        * **Day 4 (Legs & Shoulders):** Barbell Squats (4x8-12), Leg Press (3x10-15), Romanian Deadlifts (3x10-12), Overhead Press (3x8-12), Lateral Raises (3x15-20).
        * **Day 5 (Optional Core/Cardio):** 20 min core work or light cardio.
        * **Day 6 (Full Body / Hybrid):** Mix of compound movements from Week 1.
        * **Day 7 (Rest):** Complete rest.

        **Week 3-4: Progressive Overload**
        * Aim to increase weight, reps, or sets on your main lifts.
        * Introduce supersets or drop sets if comfortable.
        """
    elif "endurance" in user_goal or "run" in user_goal:
        ai_generated_plan = """
        **Month 1: Endurance Building Focus**

        **Week 1-2: Base Building**
        * **Day 1 (Run):** 30 min easy pace.
        * **Day 2 (Cross-Training):** 45 min cycling or swimming.
        * **Day 3 (Rest):**
        * **Day 4 (Run):** 40 min easy pace, include 4 x 30s strides at the end.
        * **Day 5 (Strength - Full Body):** Bodyweight squats (3x15), Lunges (3x12), Plank (3x45s), Push-ups (3xMax).
        * **Day 6 (Long Run):** 60 min easy pace.
        * **Day 7 (Rest):** Complete rest.

        **Week 3-4: Introduce Intervals & Longer Efforts**
        * **Intervals:** Replace one easy run with 10 min warm-up, 6 x 800m repeats at a challenging pace with equal rest, 10 min cool-down.
        * **Long Run:** Increase to 75-90 min.
        * **Cross-Training:** Maintain or increase intensity.
        """
    else:
        ai_generated_plan = """
        **Month 1: General Fitness & Well-being**

        This plan is designed to improve overall fitness, strength, and cardiovascular health.

        * **Day 1 (Full Body Strength):**
            - Squats: 3 sets of 10-12 reps
            - Push-ups: 3 sets to failure
            - Dumbbell Rows: 3 sets of 10-12 reps
            - Plank: 3 sets of 45-60 seconds
        * **Day 2 (Cardio):** 45 minutes of moderate intensity cardio (e.g., brisk walking, cycling, elliptical).
        * **Day 3 (Rest/Active Recovery):** Light stretching, yoga, or a leisurely walk.
        * **Day 4 (Lower Body Focus):**
            - Lunges: 3 sets of 10-12 reps per leg
            - Glute Bridges: 3 sets of 15-20 reps
            - Calf Raises: 3 sets of 15-20 reps
        * **Day 5 (Upper Body Focus):**
            - Overhead Press: 3 sets of 8-12 reps
            - Incline Push-ups: 3 sets to failure
            - Bicep Curls: 3 sets of 10-15 reps
            - Triceps Dips (assisted if needed): 3 sets to failure
        * **Day 6 (Cardio/HIIT):** 20 minutes of high-intensity interval training (e.g., 1 min high effort, 1 min rest, repeat).
        * **Day 7 (Rest):** Complete rest.

        Remember to listen to your body and adjust intensity as needed. Warm-up before and cool-down after each workout. Stay hydrated and fuel your body properly!
        """
    # --- End Rule-Based Plan Generation ---

    # --- Save the goal and generated plan to MongoDB ---
    if 'user_email' in session: # Ensure a user is logged in
        plan_entry = {
            'user_email': session['user_email'], # Corrected: Added missing ' and ]
            'goal': user_goal,
            'plan_content': ai_generated_plan,
            'timestamp': datetime.now(),
            'plan_type': 'goal_mapping' # Distinguish from 'adaptive' plans
        }
        try:
            workout_plans_collection.insert_one(plan_entry)
            flash("Your workout plan has been saved successfully!")
        except Exception as e:
            print(f"Error saving workout plan to DB: {e}")
            flash("There was an issue saving your plan. Please try again.")
    else:
        # If user is not logged in, we still generate the plan, but don't save
        flash("You are not logged in. Your workout plan was generated but not saved.")

    return render_template('ai_plan_display.html',
                           goal=user_goal,
                           plan=ai_generated_plan)

@app.route('/build_workout')
def build_workout():
    if 'user_email' not in session:
        flash("Please log in to build a workout.")
        return redirect(url_for('login'))
    # You might fetch exercises from your database here to pass to the template
    # exercises = db.exercises.find({}) # Example
    print("DEBUG: Entering build_workout route and rendering workout_builder.html") # Added debug print
    return render_template('workout_builder.html')

# --- Route to save custom workout from JavaScript ---
@app.route('/save_custom_workout', methods=['POST'])
def save_custom_workout():
    if 'user_email' not in session:
        return jsonify({'success': False, 'message': 'User not logged in'}), 401

    try:
        workout_details = request.json # Get the JSON data sent from the front-end
        user_email = session['user_email']

        # --- DEBUG: Print raw JSON received ---
        print(f"DEBUG: save_custom_workout received JSON: {workout_details}")

        # Example structure to save in MongoDB:
        workout_document = {
            'user_email': user_email,
            'plan_type': 'custom', # To distinguish from other plan types
            'created_on': datetime.now(),
            'workout_session': workout_details # This holds the array of exercises
        }

        # Save to MongoDB
        result = custom_workouts_collection.insert_one(workout_document) # Using the new collection

        return jsonify({'success': True, 'message': 'Workout saved successfully!', 'workout_id': str(result.inserted_id)})

    except Exception as e:
        print(f"Error saving custom workout: {e}")
        return jsonify({'success': False, 'message': f'Failed to save workout: {e}'}), 500

# --- NEW: Route to start a custom workout session (receives data from JS) ---
@app.route('/start_custom_workout', methods=['POST'])
def start_custom_workout():
    if 'user_email' not in session:
        # User not logged in, cannot start workout
        return jsonify({'success': False, 'message': 'Please log in to start a workout.'}), 401

    workout_data = request.json
    # --- DEBUG: Print raw JSON received from JS via request.json ---
    print(f"DEBUG (start_custom_workout): request.json received: {workout_data}")

    if not workout_data:
        # This means the JSON body was empty or not valid JSON
        print("DEBUG (start_custom_workout): No workout data provided in request.json.")
        return jsonify({'success': False, 'message': 'No workout data provided to start'}), 400

    # Store workout data in session. This is crucial because redirects lose POST data.
    session['current_workout_data'] = workout_data
    print(f"DEBUG (start_custom_workout): Stored in session: {session['current_workout_data']}")

    # Use url_for to generate the URL for the workout player page
    return jsonify({'success': True, 'redirect_url': url_for('start_workout_page')})

# --- NEW: Route to render the workout player page ---
@app.route('/start_workout_page')
def start_workout_page():
    # Retrieve workout data from session
    # Use .pop() to get the data and remove it from the session, so it's fresh for each workout
    workout_data = session.pop('current_workout_data', None)

    # --- DEBUG: Check retrieved data and its type ---
    print(f"DEBUG (start_workout_page): workout_data retrieved from session: {workout_data}")
    print(f"DEBUG (start_workout_page): Type of workout_data: {type(workout_data)}")

    if workout_data is None:
        # If no workout data in session, redirect back to builder or an error page
        flash('No workout to start. Please build a workout first.', 'error')
        return redirect(url_for('build_workout')) # Redirect to the workout builder page

    # Now that we've confirmed workout_data is NOT None, it should be JSON-serializable
    # if it was valid JSON when stored in the session.
    return render_template('start_workout.html', workout_data=workout_data)


if __name__ == '__main__':
    app.run(debug=True)