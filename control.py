import subprocess
import threading
import time
import os
import sys
from flask import Flask, render_template, jsonify, request
import signal
import psutil
from datetime import datetime

application = Flask(__name__)

# Global variables to track bot process
bot_process = None
bot_status = "stopped"  # stopped, running, error
bot_output = []
max_output_lines = 100

def log_message(message):
    """Add a message to bot_output with timestamp for web interface visibility."""
    global bot_output
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] {message}"
    bot_output.append(log_entry)
    print(message)  # Also print to console
    # Keep only the last max_output_lines
    if len(bot_output) > max_output_lines:
        bot_output = bot_output[-max_output_lines:]

def find_python_executable():
    """
    Find the actual Python executable, especially important in WSGI/uWSGI environments
    where sys.executable might point to uwsgi instead of python.
    """
    # If sys.executable is a valid python, use it
    if 'python' in sys.executable.lower() and os.path.exists(sys.executable):
        return sys.executable
    
    # Common Python executable names and locations
    python_candidates = [
        'python3',
        'python',
        '/usr/bin/python3',
        '/usr/local/bin/python3',
        '/usr/bin/python',
        sys.executable.replace('uwsgi', 'python3'),  # Try replacing uwsgi with python3
    ]
    
    # Try to find python using 'which' command
    try:
        result = subprocess.run(['which', 'python3'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            python_path = result.stdout.strip()
            if python_path and os.path.exists(python_path):
                return python_path
    except Exception:
        pass
    
    # Try each candidate
    for candidate in python_candidates:
        try:
            # Test if it's a valid python
            result = subprocess.run([candidate, '--version'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0 and 'python' in result.stdout.lower() + result.stderr.lower():
                return candidate
        except Exception:
            continue
    
    # Fallback to just 'python3' and hope it's in PATH
    return 'python3'

def setup_virtual_environment():
    """
    Automatically set up virtual environment and install dependencies.
    Returns the path to the Python executable to use.
    """
    script_dir = os.path.dirname(os.path.abspath(__file__))
    venv_dir = os.path.join(script_dir, 'myenv')
    venv_python = os.path.join(venv_dir, 'bin', 'python')
    requirements_file = os.path.join(script_dir, 'requirements.txt')
    
    # Check if virtual environment already exists and is valid
    if os.path.exists(venv_python):
        # Verify that required modules are installed
        try:
            # Check for all critical modules
            check_cmd = [venv_python, '-c', 'import telegram, requests, flask; print("OK")']
            result = subprocess.run(check_cmd, capture_output=True, text=True, timeout=10)
            if result.returncode == 0 and 'OK' in result.stdout:
                log_message(f"✅ Virtual environment ready at: {venv_dir}")
                return venv_python
            else:
                log_message(f"⚠️  Virtual environment incomplete, missing modules. Reinstalling...")
        except Exception as e:
            log_message(f"⚠️  Virtual environment check failed: {e}")
    
    # Find the real Python executable
    python_exe = find_python_executable()
    log_message(f"🔍 Found Python executable: {python_exe}")
    
    # Virtual environment doesn't exist or is incomplete - create it
    log_message(f"📦 Setting up virtual environment at: {venv_dir}")
    try:
        # Create virtual environment
        log_message("Creating virtual environment...")
        subprocess.run([python_exe, '-m', 'venv', venv_dir], check=True, capture_output=True, text=True)
        log_message("✅ Virtual environment created")
        
        # Upgrade pip
        log_message("Upgrading pip...")
        pip_executable = os.path.join(venv_dir, 'bin', 'pip')
        subprocess.run([pip_executable, 'install', '--upgrade', 'pip'], check=True, capture_output=True, text=True)
        
        # Install requirements
        if os.path.exists(requirements_file):
            log_message(f"📥 Installing dependencies from {requirements_file}...")
            result = subprocess.run([pip_executable, 'install', '-r', requirements_file], 
                                  capture_output=True, text=True, timeout=300)
            if result.returncode != 0:
                log_message(f"⚠️ Warning during installation: {result.stderr}")
            log_message("✅ Dependencies installed successfully")
        else:
            log_message(f"⚠️  Warning: {requirements_file} not found, installing essential packages...")
            # Install essential packages manually
            essential_packages = [
                'Flask==2.3.3',
                'Werkzeug==2.3.7',
                'python-telegram-bot==20.6',
                'python-dotenv==1.0.0',
                'psutil==5.8.0',
                'requests'
            ]
            for package in essential_packages:
                log_message(f"Installing {package}...")
                subprocess.run([pip_executable, 'install', package], 
                             check=True, capture_output=True, text=True)
            log_message("✅ Essential packages installed")
        
        log_message(f"🎉 Virtual environment setup complete!")
        return venv_python
        
    except subprocess.CalledProcessError as e:
        log_message(f"❌ Error setting up virtual environment: {e}")
        if hasattr(e, 'stderr') and e.stderr:
            log_message(f"Error details: {e.stderr}")
        log_message(f"⚠️ Attempting to install packages to user directory instead...")
        
        # Try installing to user directory as fallback
        try:
            if os.path.exists(requirements_file):
                log_message(f"Installing to --user directory...")
                subprocess.run([python_exe, '-m', 'pip', 'install', '--user', '-r', requirements_file],
                             check=True, capture_output=True, text=True, timeout=300)
                log_message("✅ Packages installed to user directory")
            return python_exe
        except Exception as user_install_error:
            log_message(f"❌ User install also failed: {user_install_error}")
            return python_exe
            
    except Exception as e:
        log_message(f"❌ Unexpected error during setup: {e}")
        log_message(f"Falling back to Python executable...")
        return find_python_executable()

def start_bot():
    global bot_process, bot_status, bot_output
    try:
        # Stop any existing process first
        stop_bot()
        
        # Give the process time to fully terminate before starting a new one
        time.sleep(0.5)

        # Set up virtual environment and get Python executable
        python_executable = setup_virtual_environment()

        # Start the bot process with environment variables for timeout handling
        env = os.environ.copy()
        # Set environment variables to handle timeout and network issues more gracefully
        env['PYTHONUNBUFFERED'] = '1'  # Ensure output is not buffered
        env['PYTHONASYNCIODEBUG'] = '1'  # Enable async debugging

        bot_process = subprocess.Popen(
            [python_executable, 'bot.py'],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1,
            cwd=os.path.dirname(os.path.abspath(__file__)),  # Set working directory
            env=env
        )

        bot_status = "running"

        # Read output in a separate thread
        def read_output():
            global bot_output
            while True:
                try:
                    output = bot_process.stdout.readline()
                    if output == '' and bot_process.poll() is not None:
                        break
                    if output:
                        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        log_entry = f"[{timestamp}] {output.strip()}"
                        bot_output.append(log_entry)
                        # Keep only the last max_output_lines
                        if len(bot_output) > max_output_lines:
                            bot_output = bot_output[-max_output_lines:]

                except Exception as e:
                    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    error_msg = f"[{timestamp}] Error reading bot output: {str(e)}"
                    bot_output.append(error_msg)
                    break

            # Process has finished
            return_code = bot_process.poll()
            if return_code != 0:
                global bot_status
                bot_status = "error"
                timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                error_msg = f"[{timestamp}] Bot process ended with return code: {return_code}"
                bot_output.append(error_msg)

        # Start reading output in a daemon thread
        output_thread = threading.Thread(target=read_output, daemon=True)
        output_thread.start()

    except Exception as e:
        bot_status = "error"
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        bot_output.append(f"[{timestamp}] Error starting bot: {str(e)}")

def stop_bot():
    global bot_process, bot_status
    if bot_process and bot_process.poll() is None:
        try:
            # Terminate the process and all its children
            parent = psutil.Process(bot_process.pid)
            children = parent.children(recursive=True)

            # Send SIGTERM to all processes first
            for child in children:
                try:
                    child.terminate()
                except psutil.NoSuchProcess:
                    pass  # Process already terminated
            try:
                parent.terminate()
            except psutil.NoSuchProcess:
                pass  # Process already terminated

            # Wait for processes to finish gracefully (increased timeout)
            gone, still_alive = psutil.wait_procs(children + [parent], timeout=10)

            # Force kill any remaining processes after timeout
            for p in still_alive:
                try:
                    p.kill()
                except psutil.NoSuchProcess:
                    pass  # Process already terminated
        except psutil.NoSuchProcess:
            pass  # Process already terminated
        except psutil.AccessDenied:
            # If we can't kill the process due to access denied, try using subprocess methods
            try:
                bot_process.terminate()
                try:
                    bot_process.wait(timeout=5)  # Wait up to 5 seconds for process to terminate
                except subprocess.TimeoutExpired:
                    bot_process.kill()  # Force kill if it doesn't terminate in time
            except Exception as e:
                print(f"Error stopping bot: {e}")
        except Exception as e:
            print(f"Error stopping bot: {e}")
        finally:
            bot_process = None
    bot_status = "stopped"

@application.route('/')
def index():
    return render_template('index.html')

@application.route('/status')
def status():
    global bot_status, bot_output
    return jsonify({
        'status': bot_status,
        'output': '\n'.join(bot_output[-20:]) if bot_output else ''  # Show last 20 lines
    })

@application.route('/start', methods=['POST'])
def start():
    start_bot()
    return jsonify({'status': 'started'})

@application.route('/stop', methods=['POST'])
def stop():
    stop_bot()
    return jsonify({'status': 'stopped'})

@application.route('/restart', methods=['POST'])
def restart():
    stop_bot()
    time.sleep(1)  # Brief pause before restart
    start_bot()
    return jsonify({'status': 'restarted'})

if __name__ == '__main__':
    application.run(debug=True, host='0.0.0.0', port=5000)