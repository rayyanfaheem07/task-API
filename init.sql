-- PostgreSQL Schema Initialization & Seeding Script for Task API

CREATE TABLE IF NOT EXISTS tasks (
    id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    done BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);

-- Optimization Indices (Stretch Goal)
CREATE INDEX IF NOT EXISTS idx_tasks_done ON tasks (done);
CREATE INDEX IF NOT EXISTS idx_tasks_title ON tasks (title);

-- Seed initial tasks if table is empty
INSERT INTO tasks (title, done)
SELECT 'Learn FastAPI', FALSE WHERE NOT EXISTS (SELECT 1 FROM tasks);

INSERT INTO tasks (title, done)
SELECT 'Build SQLite Database', FALSE WHERE NOT EXISTS (SELECT 1 FROM tasks WHERE title = 'Build SQLite Database');

INSERT INTO tasks (title, done)
SELECT 'Master REST APIs', TRUE WHERE NOT EXISTS (SELECT 1 FROM tasks WHERE title = 'Master REST APIs');
