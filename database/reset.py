from database.db_connection import get_db

conn=get_db()
cursor=conn.cursor()

cursor.execute("""
    DROP TABLE IF EXISTS class_session;
    DROP TABLE IF EXISTS salary_rate;
    DROP TABLE IF EXISTS schedule_request;
    DROP TABLE IF EXISTS temp_class_schedule;
    DROP TABLE IF EXISTS fixed_class_schedule;
    DROP TABLE IF EXISTS attendance;
    DROP TABLE IF EXISTS student_result;
    DROP TABLE IF EXISTS student;
    DROP TABLE IF EXISTS clazz;
    DROP TABLE IF EXISTS teacher;
    DROP TABLE IF EXISTS admin_post;
    DROP TABLE IF EXISTS account;
    DROP TABLE IF EXISTS global_variable;


    CREATE TABLE account (
        account_id INT IDENTITY(1,1),
        username VARCHAR(50) UNIQUE,
        password VARCHAR(255),
        account_type VARCHAR(7),
        assigned INT DEFAULT 0, --0: chưa assign, sau đó sẽ thành id của người được assign
        account_status NVARCHAR(20) DEFAULT N'Hoạt động',
        CONSTRAINT chk_account_status CHECK(account_status IN (N'Hoạt động',N'Khóa')),
        CONSTRAINT account_pk PRIMARY KEY(account_id)
        );

    SELECT * FROM account;

    CREATE TABLE admin_post (
        post_id INT IDENTITY(1,1) PRIMARY KEY,
        post_time DATETIME,
        title NVARCHAR(100),
        content NVARCHAR(MAX),
        pinned BIT DEFAULT 0
        );

    SELECT * FROM admin_post;

    CREATE TABLE teacher (
        teacher_id INT IDENTITY(1,1) PRIMARY KEY,
        teacher_name NVARCHAR(30),
        dob DATE,
        gender NVARCHAR(3),
        phone_number VARCHAR(15),
        email VARCHAR(50),
        start_year INT,
        teacher_acc INT,
        teacher_status NVARCHAR(20) DEFAULT (N'Đang làm việc'),
        --"Đang làm việc", "Đã nghỉ"--
        teacher_level_rank INT DEFAULT 1,
        CONSTRAINT chk_teacher_status CHECK (teacher_status IN (N'Đang làm việc', N'Đã nghỉ'))
        );

    SELECT * FROM teacher;

    CREATE TABLE clazz (
        class_id INT IDENTITY(1,1) PRIMARY KEY,
        class_name VARCHAR(5),
        number_of_student INT DEFAULT 0,
        teacher_id INT,
        class_status NVARCHAR(20) DEFAULT (N'Đang diễn ra'),
        material_link VARCHAR(1000) NULL,
        class_level_rank INT DEFAULT 1,
        --"Đang diễn ra", "Đã kết thúc"--
        CONSTRAINT fk_teacher_id FOREIGN KEY (teacher_id) REFERENCES teacher(teacher_id) ON DELETE SET NULL,
        CONSTRAINT chk_class_status CHECK (class_status IN (N'Đang diễn ra', N'Đã kết thúc'))
        );


    SELECT * FROM clazz;

    CREATE TABLE student (
        student_id INT IDENTITY(1,1) PRIMARY KEY,
        student_name NVARCHAR(30),
        dob DATE,
        gender NVARCHAR(3),
        phone_number VARCHAR(15),
        email VARCHAR(50),
        class_id INT,
        student_acc INT,
        student_status NVARCHAR(20) DEFAULT (N'Đang học'),
        student_level_rank INT DEFAULT 1,
        --"Đang học","Đã nghỉ"--
        CONSTRAINT fk_class_id FOREIGN KEY (class_id) REFERENCES clazz(class_id) ON DELETE SET NULL,
        CONSTRAINT chk_student_status CHECK (student_status IN (N'Đang học', N'Đã nghỉ'))
        );

    SELECT * FROM student; 

    CREATE TABLE student_result(
        student_id INT,
        class_id INT,
        class_name VARCHAR(5),
        study_week INT,
        study_year INT,
        grade DECIMAL(4,2),
        feedback NVARCHAR(1000),
        result_status NVARCHAR(20) DEFAULT N'Chưa có điểm',
        total_homework_items INT NULL,
        lesson_name NVARCHAR(200) NULL,
        submitted_items INT NULL,
        correct_items INT NULL,
        wrong_exercises NVARCHAR(1000) NULL,
        missing_exercises NVARCHAR(1000) NULL,
        study_date DATE NOT NULL,
        --Chưa có điểm, Đã chấm
        CONSTRAINT fk_result_student_id FOREIGN KEY (student_id) REFERENCES student(student_id),
        CONSTRAINT fk_result_class_id FOREIGN KEY (class_id) REFERENCES clazz(class_id),
        CONSTRAINT pk_student_result PRIMARY KEY (student_id,class_id,study_week,study_year,study_date),
        CONSTRAINT chk_grade CHECK (grade BETWEEN 0 AND 10),
        CONSTRAINT chk_result_status CHECK (result_status IN (N'Chưa có điểm',N'Đã chấm'))
    );

    SELECT * FROM student_result;

    CREATE TABLE attendance(
        student_id INT,
        class_id INT,
        study_week INT,
        study_year INT,
        attended BIT DEFAULT 1,
        study_date DATE NOT NULL,
        CONSTRAINT fk_attendance_student_id FOREIGN KEY (student_id) REFERENCES student(student_id),
        CONSTRAINT attendance_pk PRIMARY KEY(student_id,class_id,study_week,study_year,study_date),
        CONSTRAINT fk_attendance_class_id FOREIGN KEY (class_id) REFERENCES clazz(class_id)
    );

    CREATE TABLE global_variable(
        var_name NVARCHAR(100) PRIMARY KEY,
        var_value NVARCHAR(100)
    );

    CREATE TABLE fixed_class_schedule (
        fixed_schedule_id INT IDENTITY(1,1) PRIMARY KEY,
        class_id INT NOT NULL,
        teacher_id INT NOT NULL,
        study_year INT NOT NULL,
        day_of_week INT NOT NULL,
        start_time TIME NOT NULL,
        end_time TIME NOT NULL,
        start_date DATE NULL,
        end_date DATE NULL,
        schedule_status NVARCHAR(20) DEFAULT N'Đang áp dụng',
        CONSTRAINT fk_fixed_class_id FOREIGN KEY (class_id) REFERENCES clazz(class_id),
        CONSTRAINT fk_fixed_teacher_id FOREIGN KEY (teacher_id) REFERENCES teacher(teacher_id),
        CONSTRAINT chk_fixed_day_of_week CHECK(day_of_week BETWEEN 1 AND 7),
        CONSTRAINT chk_fixed_time CHECK(start_time < end_time),
        CONSTRAINT chk_fixed_date CHECK(start_date IS NULL OR end_date IS NULL OR start_date <= end_date),
        CONSTRAINT chk_fixed_schedule_status CHECK (schedule_status IN (N'Đang áp dụng', N'Đã kết thúc'))
    );
    CREATE TABLE temp_class_schedule (
        temp_schedule_id INT IDENTITY(1,1) PRIMARY KEY,
        fixed_schedule_id INT NULL,
        class_id INT NOT NULL,
        teacher_id INT NOT NULL,
        schedule_date DATE NOT NULL,
        start_time TIME NULL,
        end_time TIME NULL,
        schedule_type NVARCHAR(20) NOT NULL,
        reason NVARCHAR(500),
        created_at DATETIME DEFAULT GETDATE(),
        CONSTRAINT fk_temp_fixed_schedule_id FOREIGN KEY (fixed_schedule_id) REFERENCES fixed_class_schedule(fixed_schedule_id),
        CONSTRAINT fk_temp_class_id FOREIGN KEY (class_id) REFERENCES clazz(class_id),
        CONSTRAINT fk_temp_teacher_id FOREIGN KEY (teacher_id) REFERENCES teacher(teacher_id),
        CONSTRAINT chk_temp_schedule_type CHECK (schedule_type IN (N'Nghỉ',N'Lịch bù',N'Đổi giờ',N'Dạy thay')),
        CONSTRAINT chk_temp_time CHECK ((schedule_type = N'Nghỉ' AND start_time IS NULL AND end_time IS NULL) OR (schedule_type IN (N'Lịch bù', N'Đổi giờ', N'Dạy thay') AND start_time IS NOT NULL AND end_time IS NOT NULL AND start_time < end_time))
    );

    CREATE TABLE schedule_request (
        request_id INT IDENTITY(1,1) PRIMARY KEY,
        fixed_schedule_id INT NOT NULL,
        class_id INT NOT NULL,
        absent_teacher_id INT NOT NULL,
        substitute_teacher_id INT NULL,
        request_date DATE NOT NULL,
        start_time TIME NOT NULL,
        end_time TIME NOT NULL,
        reason NVARCHAR(500),
        request_status NVARCHAR(30) DEFAULT N'Chờ duyệt',
        open_until DATE,
        created_at DATETIME DEFAULT GETDATE(),
        CONSTRAINT fk_req_fixed FOREIGN KEY (fixed_schedule_id) REFERENCES fixed_class_schedule(fixed_schedule_id),
        CONSTRAINT fk_req_class FOREIGN KEY (class_id) REFERENCES clazz(class_id),
        CONSTRAINT fk_req_absent_teacher FOREIGN KEY (absent_teacher_id) REFERENCES teacher(teacher_id),
        CONSTRAINT fk_req_sub_teacher FOREIGN KEY (substitute_teacher_id) REFERENCES teacher(teacher_id),
        CONSTRAINT chk_req_status CHECK(request_status IN (N'Chờ duyệt',N'Đã mở quest',N'Đã nhận dạy thay',N'Đã duyệt dạy thay',N'Đã duyệt nghỉ',N'Từ chối')),
        CONSTRAINT uq_schedule_request UNIQUE(fixed_schedule_id, absent_teacher_id, request_date)
    );
    CREATE TABLE salary_rate (
        salary_rate_id INT IDENTITY(1,1) PRIMARY KEY, 
        class_level_rank INT NOT NULL, 
        min_students INT NOT NULL, 
        max_students INT NOT NULL, 
        salary_per_session DECIMAL(18,2) NOT NULL, 
        is_active BIT DEFAULT 1,
        CONSTRAINT chk_salary_range CHECK(min_students <= max_students),
        CONSTRAINT chk_salary_amount CHECK(salary_per_session >= 0)
    );

    CREATE TABLE class_session (
        session_id INT IDENTITY(1,1) PRIMARY KEY, 
        class_id INT NOT NULL, 
        teacher_id INT NOT NULL, 
        study_date DATE NOT NULL, 
        study_week INT NOT NULL, 
        study_year INT NOT NULL, 
        start_time TIME NOT NULL, 
        end_time TIME NOT NULL, 
        salary_amount DECIMAL(18,2) NULL, 
        salary_finalized BIT DEFAULT 0,
        created_at DATETIME DEFAULT GETDATE(), 
        CONSTRAINT fk_session_class FOREIGN KEY(class_id) REFERENCES clazz(class_id), 
        CONSTRAINT fk_session_teacher FOREIGN KEY(teacher_id) REFERENCES teacher(teacher_id), 
        CONSTRAINT uq_session UNIQUE(class_id,teacher_id,study_date,start_time,end_time));

    INSERT INTO global_variable VALUES (N'study_year',N'2025');
    INSERT INTO global_variable VALUES (N'study_year_start_month',N'9');
    INSERT INTO global_variable VALUES (N'study_year_end_month',N'6');
    INSERT INTO global_variable VALUES (N'study_year_start_day',N'1');
    INSERT INTO global_variable VALUES (N'study_year_end_day',N'30');
    """)

"""cursor.execute("DELETE FROM student")
cursor.execute("DELETE FROM clazz")
cursor.execute("DELETE FROM teacher")
cursor.execute("DELETE FROM admin_post")
cursor.execute("DELETE FROM account")

cursor.execute("DBCC CHECKIDENT ('student', RESEED, 0)")
cursor.execute("DBCC CHECKIDENT ('clazz', RESEED, 0)")
cursor.execute("DBCC CHECKIDENT ('teacher', RESEED, 0)")
cursor.execute("DBCC CHECKIDENT ('admin_post', RESEED, 0)")
cursor.execute("DBCC CHECKIDENT ('account', RESEED, 0)")"""

conn.commit()
conn.close()