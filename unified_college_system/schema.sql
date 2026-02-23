
CREATE DATABASE college_unified_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE college_unified_db;

-- 1. COLLEGES TABLE (The Master Table)
CREATE TABLE colleges (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(150) UNIQUE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. USERS TABLE
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    username VARCHAR(150) NOT NULL,
    email VARCHAR(150) UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('admin', 'student', 'staff', 'cse_hod', 'ec_hod', 'warden') NOT NULL,
    full_name VARCHAR(150),
    department VARCHAR(50),
    contact_no VARCHAR(20),
    profile_image VARCHAR(255) DEFAULT 'default.png',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE,
    -- This allows 'admin' to exist in multiple colleges
    UNIQUE KEY unique_user_per_college (username, college_id)
);

-- 3. STUDENT PROFILE
CREATE TABLE students (
    student_id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    user_id INT UNIQUE,
    roll_no VARCHAR(50) NOT NULL,
    branch VARCHAR(50),
    year VARCHAR(20),
    semester INT,
    parent_name VARCHAR(100),
    parent_contact VARCHAR(20),
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- 4. STAFF PROFILE
CREATE TABLE staff (
    staff_id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    user_id INT UNIQUE,
    branch VARCHAR(50),
    contact_no VARCHAR(20),
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- 5. ACADEMIC: SUBJECTS
CREATE TABLE subjects (
    sub_code VARCHAR(50),
    college_id INT NOT NULL,
    sub_name VARCHAR(255) NOT NULL,
    branch VARCHAR(50),
    year INT,
    semester INT,
    PRIMARY KEY (sub_code, college_id),
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE
);

-- 6. ACADEMIC: MARKS
CREATE TABLE marks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    student_id INT,
    sub_code VARCHAR(50),
    mid1 FLOAT, mid2 FLOAT, internal FLOAT, end_sem FLOAT, 
    total FLOAT, 
    risk VARCHAR(20),
    updated_on TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- 7. ACADEMIC: UPLOADED FILES
CREATE TABLE uploaded_files (
    id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    file_name VARCHAR(255),
    original_file_name VARCHAR(255),
    exam_type VARCHAR(20),
    uploaded_by INT,
    uploaded_on DATETIME DEFAULT CURRENT_TIMESTAMP,
    note TEXT,
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE,
    FOREIGN KEY (uploaded_by) REFERENCES users(id)
);

-- 8. ATTENDANCE: SEMESTERS
CREATE TABLE semesters (
    id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    branch VARCHAR(100),
    semester_num INT,
    start_date DATE,
    end_date DATE,
    is_active BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE
);

-- 9. ATTENDANCE: DAILY LOG
CREATE TABLE attendance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    student_id INT,
    staff_id INT,
    date DATE NOT NULL,
    period INT,
    subject VARCHAR(100),
    status ENUM('Present', 'Absent'),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE,
    FOREIGN KEY (staff_id) REFERENCES staff(staff_id)
);

-- 10. HOSTEL: LEAVE REQUESTS
CREATE TABLE requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    student_id INT,
    student_name VARCHAR(100),
    branch VARCHAR(20),
    reason TEXT,
    from_date DATE,
    to_date DATE,
    status VARCHAR(50) DEFAULT 'Pending (HOD)',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
);

-- 11. HOSTEL: NOTIFICATIONS
CREATE TABLE notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    to_role VARCHAR(50),
    message TEXT,
    time DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE
);

-- 12. HOSTEL: HOD DECISIONS
CREATE TABLE hod_reasons (
    id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    student_id INT,
    hod_name VARCHAR(100),
    hod_role VARCHAR(50),
    reason TEXT,
    time DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE
);

-- 13. HOSTEL: FACE DATA
CREATE TABLE faces (
    id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    name VARCHAR(100),
    image LONGBLOB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE
);

-- 14. SETTINGS
CREATE TABLE settings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    college_id INT NOT NULL,
    setting_key VARCHAR(50),
    setting_value VARCHAR(255),
    FOREIGN KEY (college_id) REFERENCES colleges(id) ON DELETE CASCADE
);
USE college_unified_db;

-- Rename the column and change type to match the logic
ALTER TABLE students CHANGE COLUMN year exam_year INT;

select * from students;