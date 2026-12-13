# Todo App (FastAPI + MySQL)

Admin aur normal users wala todo app.

- **Admin**: saare tasks dekh sakta hai, kisi bhi user ko task assign kar sakta hai, users delete kar sakta hai
- **User**: register karke apne tasks add / update / delete kar sakta hai (sirf apne tasks dikhte hain)

## Step-by-step setup

### Step 1: Software install karo
- Python 3.9+ (python.org)
- MySQL Server + MySQL Workbench (dev.mysql.com)

### Step 2: Database banao
1. MySQL Workbench kholo aur apne server se connect karo
2. `database.sql` file open karo
3. Poori file select karke Run karo (bijli wala icon)
4. Check karo: `SHOW TABLES;` -> `users` aur `tasks` dikhne chahiye (`USE todo_app;` pehle)

### Step 3: Project folder mein jao aur virtual environment banao
```bash
cd todo_app
python -m venv venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux
pip install -r requirements.txt
```

### Step 4: MySQL password set karo
`main.py` mein `DB_CONFIG` ke andar `your_mysql_password` ki jagah apna MySQL root password likho.
Ya environment variable use karo: `DB_PASSWORD`.

### Step 5: App chalao
```bash
uvicorn main:app --reload
```

### Step 6: Browser mein kholo
http://127.0.0.1:8000

- Admin login: username `admin`, password `admin123` (pehli baar start par auto-create hota hai)
- Naya user: "Naya account banao" par click karke register karo
- API docs (testing ke liye): http://127.0.0.1:8000/docs

## Project structure
```
todo_app/
  main.py            # FastAPI backend (API + auth)
  database.sql       # MySQL tables + useful queries
  requirements.txt
  static/index.html  # Frontend (HTML/CSS/JS)
```

## Common errors
- `Access denied for user 'root'`: password galat hai `DB_CONFIG` mein
- `Unknown database 'todo_app'`: `database.sql` run nahi kiya
- `Can't connect to MySQL server`: MySQL service band hai, start karo

## Important (production se pehle)
- Admin ka default password badlo
- `SECRET_KEY` apna random string rakho
- HTTPS use karo
