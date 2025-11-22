from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import os
import sqlite3
import tensorflow as tf
import numpy as np
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'your_secret_key'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['OUTPUT_FOLDER'] = 'output'
app.config['DATABASE'] = 'database.db'

# Load the trained model
model = tf.keras.models.load_model('model/Mymodel.h5')

# Ensure necessary folders exist
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
os.makedirs(app.config['OUTPUT_FOLDER'], exist_ok=True)
for category in ['Benign', 'Pre', 'Pro', 'Early']:
    os.makedirs(os.path.join(app.config['OUTPUT_FOLDER'], category), exist_ok=True)

# Database connection
def connect_db():
    return sqlite3.connect(app.config['DATABASE'])

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])

        with connect_db() as db:
            cursor = db.cursor()
            try:
                cursor.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, password))
                db.commit()
                flash('Registration successful! Please login.', 'success')
                return redirect(url_for('index'))
            except sqlite3.IntegrityError:
                flash('Username already exists.', 'danger')
    return render_template('register.html')

@app.route('/login', methods=['POST'])
def login():
    username = request.form['username']
    password = request.form['password']

    with connect_db() as db:
        cursor = db.cursor()
        cursor.execute('SELECT id, password FROM users WHERE username = ?', (username,))
        user = cursor.fetchone()

        if user and check_password_hash(user[1], password):
            session['user_id'] = user[0]
            session['username'] = username
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid credentials', 'danger')
            return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('index'))
    return render_template('dashboard.html', username=session['username'])

@app.route('/upload', methods=['POST'])
def upload():
    if 'user_id' not in session:
        flash("Please log in first", "danger")
        return redirect(url_for('index'))

    if 'file' not in request.files:
        flash('No file part', 'danger')
        return redirect(url_for('dashboard'))
    
    file = request.files['file']
    if file.filename == '':
        flash('No selected file', 'danger')
        return redirect(url_for('dashboard'))
    
    if file:
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        
        # Predict
        img = tf.keras.preprocessing.image.load_img(filepath, target_size=(224, 224))
        img_array = tf.keras.preprocessing.image.img_to_array(img)
        img_array = np.expand_dims(img_array, axis=0) / 255.0
        prediction = model.predict(img_array)
        labels = ['Benign', 'Pre', 'Pro', 'Early']
        predicted_label = labels[np.argmax(prediction)]
        
        # Save history
        with connect_db() as db:
            cursor = db.cursor()
            cursor.execute('INSERT INTO history (user_id, filename, prediction, timestamp) VALUES (?, ?, ?, ?)',
                           (session['user_id'], filename, predicted_label, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            db.commit()
        
        flash(f'Prediction: {predicted_label}', 'success')
        return redirect(url_for('dashboard'))

@app.route('/history')
def history():
    if 'user_id' not in session:
        return redirect(url_for('index'))

    with connect_db() as db:
        cursor = db.cursor()
        cursor.execute("SELECT filename, prediction, timestamp FROM history WHERE user_id = ?", (session['user_id'],))
        history_records = cursor.fetchall()

    return render_template('history.html', history=history_records)

@app.route('/batch_upload', methods=['POST'])
def batch_upload():
    if 'user_id' not in session:
        flash("Please log in first", "danger")
        return redirect(url_for('index'))

    input_dir = request.form['input_dir']
    if not os.path.exists(input_dir):
        flash('Input directory does not exist', 'danger')
        return redirect(url_for('dashboard'))
    
    for filename in os.listdir(input_dir):
        filepath = os.path.join(input_dir, filename)
        img = tf.keras.preprocessing.image.load_img(filepath, target_size=(224, 224))
        img_array = tf.keras.preprocessing.image.img_to_array(img)
        img_array = np.expand_dims(img_array, axis=0) / 255.0
        prediction = model.predict(img_array)
        labels = ['Benign', 'Pre', 'Pro', 'Early']
        predicted_label = labels[np.argmax(prediction)]
        output_path = os.path.join(app.config['OUTPUT_FOLDER'], predicted_label, filename)
        os.rename(filepath, output_path)
    
    flash('Batch classification completed!', 'success')
    return redirect(url_for('dashboard'))

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)
