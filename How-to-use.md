# How to Use EduSuite IMS 🚀

Welcome to your new Institute Management System! Getting everything running on a brand-new computer is incredibly simple. We've built an automated **Single-Button Setup System** that configures everything for you so you never have to guess at any code.

## Prerequisites
Before you start, make sure you have the following installed on the Windows computer:
1. **Python 3.10+**: Download from [python.org](https://www.python.org/downloads/). 
   *(Crucial: During installation, make sure to check the box that says **"Add Python to PATH"** before clicking Install).*

---

## 🚀 1-Click Launch (The Easy Way)

1. **Extract or Copy** the `IMS` folder to your new computer (e.g., to your Desktop or `D:\` drive).
2. Open the `IMS` folder.
3. Fully automated launch: **Double-click the `setup.bat` file**.

### What happens when you double-click `setup.bat`?
- **Step 1:** It instantly builds an isolated Python Virtual Environment so it doesn't mess with your main PC settings.
- **Step 2:** It reads the application requirements and automatically downloads/installs all required components (Django, PostgreSQL connectors, etc).
- **Step 3:** It synchronizes the massive database architecture seamlessly without needing manual migration commands.
- **Step 4:** It securely turns your PC into a live, local web server!

Once the black command console stops scrolling and says `Starting development server at http://0.0.0.0:8080/`, your application is live.

4. Open your web browser (Chrome, Edge, Safari).
5. Go to: **[http://127.0.0.1:8080/](http://127.0.0.1:8080/)**

---

## 🌐 2. Using on Other Devices (Local Network / LAN)

You can use this system from other computers, tablets, or phones connected to the same Wi-Fi or local network!

1. **Find the Host Computer's IP Address**:
   - On the computer running `setup.bat`, open a new Command Prompt.
   - Type `ipconfig` and press Enter.
   - Look for **IPv4 Address** (it usually looks like `192.168.1.XX`).
2. **Access from another device**:
   - Open the web browser on the other device.
   - Type `http://[IP-ADDRESS]:8080` (Replace `[IP-ADDRESS]` with the number you found).
   - Example: `http://192.168.1.15:8080`

> **Note**: Make sure your Windows Firewall allows traffic on port **8080** if you have trouble connecting from other devices.

---

## 🛡️ Creating Your Master Admin Account

Since this is a fresh setup on a new computer, the database will be blank. You'll need to create the first `SuperAdmin` account to log into the control panel.

1. Keep the `setup.bat` server running.
2. Open a **new Command Prompt** window inside the `IMS\src` folder.
3. Run these two lines to activate the system and create your master password:
   ```cmd
   ..\venv\Scripts\activate
   python manage.py createsuperuser
   ```
4. Enter your desired Username, Email, and Password when prompted.
5. You can now use those exact credentials to log in!

---

## 🛑 How to Stop the System
When you are done for the day, simply click on the black command-line window running `setup.bat` and press **CTRL + C**. This safely shuts down the server.

To start it back up again the next morning, just double-click `setup.bat` again!
