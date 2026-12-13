-- Todo App database (MySQL)
CREATE DATABASE IF NOT EXISTS todo_app CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE todo_app;

-- Users table: admin aur normal users dono yahin
CREATE TABLE IF NOT EXISTS users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    username      VARCHAR(50)  NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('admin','user') NOT NULL DEFAULT 'user',
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Tasks table: har task kisi user ka hota hai
CREATE TABLE IF NOT EXISTS tasks (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    title       VARCHAR(200) NOT NULL,
    description TEXT,
    status      ENUM('pending','in_progress','done') NOT NULL DEFAULT 'pending',
    user_id     INT NOT NULL,          -- task kiska hai
    created_by  INT NOT NULL,          -- task kisne banaya (admin ya khud user)
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id)    REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE CASCADE
);

CREATE INDEX idx_tasks_user ON tasks(user_id);

-- ---------------------------------------------------------
-- Useful queries (practice / interview ke liye bhi acche hain)
-- ---------------------------------------------------------
-- Saare tasks owner ke naam ke saath (admin view)
-- SELECT t.id, t.title, t.status, u.username
-- FROM tasks t JOIN users u ON u.id = t.user_id
-- ORDER BY t.created_at DESC;

-- Ek user ke tasks
-- SELECT * FROM tasks WHERE user_id = 2;

-- Status ke hisaab se count
-- SELECT status, COUNT(*) AS total FROM tasks GROUP BY status;

-- Har user ke kitne tasks hain
-- SELECT u.username, COUNT(t.id) AS total_tasks
-- FROM users u LEFT JOIN tasks t ON t.user_id = u.id
-- GROUP BY u.id;

-- Task done mark karna
-- UPDATE tasks SET status = 'done' WHERE id = 1;

-- Task delete karna
-- DELETE FROM tasks WHERE id = 1;

-- Note: Admin user app start hone par automatically ban jata hai
-- (username: admin, password: admin123). Login ke baad password badal lena.
