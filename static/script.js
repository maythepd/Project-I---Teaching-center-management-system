function showToast(message, type){
    const toast=document.getElementById("toast");
    const toast_child=document.createElement("div");

    toast_child.className="toast-item "+type;
    toast_child.innerText=message;

    if(type==="success"){
        toast_child.style.backgroundColor="green";
    } else if(type==="error"){
        toast_child.style.backgroundColor="red";
    } else {
        toast_child.style.backgroundColor="orange";
    }

    toast.appendChild(toast_child);

    setTimeout(()=>{toast_child.remove();}, 3000);
}
function editPin(post_id){
    if (!confirm("Bạn có chắc muốn bỏ ghim/ghim bài viết này?")) {
        return; 
    }
    $.ajax({
        url: "/admin/edit_pin",
        method: "POST",
        contentType: "application/json",
        data: JSON.stringify({
            post_id: post_id
        }),
        success: function(res){
            if (res.status==="success"){
                localStorage.setItem("toastMessage", "Đã bỏ ghim/ghim bài");
                localStorage.setItem("toastType", "success");
                location.reload();
            }else{
                showToast("Có lỗi xảy ra","error");
            }
        },
        error: function(){
            showToast("Có lỗi xảy ra","error");
        }
    });
}
function deletePost(post_id){
    if (!confirm("Bạn có chắc muốn xóa bài viết này?")) {
        return; 
    }
    $.ajax({
        url: "/admin/delete_post",
        method: "POST",
        contentType: "application/json",
        data: JSON.stringify({
            post_id: post_id
        }),
        success: function(res){
            if (res.status==="success"){
                localStorage.setItem("toastMessage", "Đã xóa bài");
                localStorage.setItem("toastType", "success");
                location.reload();
            }else{
                showToast("Có lỗi xảy ra","error");
            }
        },
        error: function(){
            showToast("Có lỗi xảy ra","error");
        }
    });
}
window.onload=function(){
    const msg=localStorage.getItem("toastMessage");
    const type=localStorage.getItem("toastType");
    if(msg){
        showToast(msg, type);
        localStorage.removeItem("toastMessage");
        localStorage.removeItem("toastType");
    }
}
document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll(".has-schedule").forEach(cell => {
        cell.addEventListener("click", function () {
            const date = this.dataset.date;
            const schedules = JSON.parse(this.dataset.schedules);

            document.getElementById("selected-date").innerText = "Ngày: " + date;

            const list = document.getElementById("schedule-list");
            list.innerHTML = "";

            schedules.forEach(item => {
                list.innerHTML += `
                    <div class="schedule-item">
                        <div><b>Mã lớp:</b> ${item.class_id}</div>
                        <div><b>Tên lớp:</b> ${item.class_name}</div>
                        <div><b>Số học sinh:</b> ${item.number_of_student}</div>
                        <div><b>Thời gian:</b> ${item.start_time} - ${item.end_time}</div>
                        <div><b>Loại:</b> ${item.type}</div>

                        ${item.type === "Cố định" ? `
                            ${
                                item.absence_status
                                ? `<button class="absence-btn ${getAbsenceClass(item.absence_status)}" disabled>
                                        ${item.absence_status}
                                </button>`
                                : `<a class="absence-btn absence-none"
                                        href="/teacher_request_absence/${item.fixed_schedule_id}/${date}">
                                        Xin nghỉ
                                </a>`
                            }
                        ` : ""}
                    </div>
                `;
            });
        });
    });
});
document.addEventListener("DOMContentLoaded", function () {
    const classSelect = document.getElementById("change_class_id");
    const oldTeacherInput = document.getElementById("old_teacher");

    if (classSelect && oldTeacherInput) {
        classSelect.addEventListener("change", function () {
            const selectedOption = this.options[this.selectedIndex];
            const teacher = selectedOption.dataset.teacher || "Chưa có giáo viên";

            oldTeacherInput.value = teacher;
        });
    }
});
document.addEventListener("DOMContentLoaded", function () {
    const studentSelect = document.getElementById("assign_student_id");
    const oldClassInput = document.getElementById("old_class");

    if (studentSelect && oldClassInput) {
        studentSelect.addEventListener("change", function () {
            const selectedOption = this.options[this.selectedIndex];
            const currentClass = selectedOption.dataset.class || "Chưa có lớp";

            oldClassInput.value = currentClass;
        });
    }
});

function calculateGrades(){
    const totalInput=document.querySelector("input[name='total_homework_items']");
    const total=parseFloat(totalInput.value);

    document.querySelectorAll("input[name^='correct_items_']").forEach(input=>{
        const correct=parseFloat(input.value);
        const row=input.closest("tr");
        const gradeCell=row.querySelector(".grade-preview");

        if(total>0 && correct>=0){
            gradeCell.innerText=((correct/total)*10).toFixed(2);
        }else{
            gradeCell.innerText="";
        }
    });
}

document.addEventListener("DOMContentLoaded", function(){
    const totalInput=document.querySelector("input[name='total_homework_items']");
    if(totalInput){
        totalInput.addEventListener("input",calculateGrades);
    }
});
function getAbsenceClass(status){
    if(status==="Chờ duyệt"){
        return "absence-waiting";
    }
    if(status==="Đã mở quest"){
        return "absence-open";
    }
    if(status==="Đã nhận dạy thay"){
        return "absence-substitute";
    }
    if(status==="Đã duyệt dạy thay"){
        return "absence-approved";
    }
    if(status==="Đã duyệt nghỉ"){
        return "absence-absence";
    }
    if(status==="Từ chối"){
        return "absence-rejected";
    }
    return "absence-default";
}
document.addEventListener("DOMContentLoaded", function () {
    function filterTeacherByClass(classSelect, teacherSelect) {
        if (!classSelect || !teacherSelect) return;

        function timeOverlap(aStart, aEnd, bStart, bEnd) {
            return !(aEnd <= bStart || aStart >= bEnd);
        }

        function dateOverlap(aStart, aEnd, bStart, bEnd) {
            return !(aEnd < bStart || aStart > bEnd);
        }

        function teacherHasConflict(teacherSchedules, classSchedules, changeDate) {
            if (!changeDate) return false;

            return classSchedules.some(cls => {
                const clsStart = cls.start_date > changeDate ? cls.start_date : changeDate;
                const clsEnd = cls.end_date;

                return teacherSchedules.some(ts => {
                    return ts.day_of_week === cls.day_of_week
                        && timeOverlap(ts.start_time, ts.end_time, cls.start_time, cls.end_time)
                        && dateOverlap(ts.start_date, ts.end_date, clsStart, clsEnd);
                });
            });
        }

        function applyFilter() {
            const selectedClass = classSelect.options[classSelect.selectedIndex];
            const classRank = parseInt(selectedClass?.dataset.rank || "1");
            const classSchedules = JSON.parse(selectedClass?.dataset.schedules || "[]");

            const form = classSelect.closest("form");
            const changeDateInput = form?.querySelector('input[name="change_date"]');
            const changeDate = changeDateInput?.value || "";

            Array.from(teacherSelect.options).forEach(function (opt) {
                if (!opt.value) {
                    opt.hidden = false;
                    return;
                }

                const teacherRank = parseInt(opt.dataset.rank || "1");
                const teacherSchedules = JSON.parse(opt.dataset.schedules || "[]");

                const rankInvalid = teacherRank < classRank;
                const conflict = teacherHasConflict(teacherSchedules, classSchedules, changeDate);

                opt.hidden = rankInvalid || conflict;
            });

            const selectedTeacher = teacherSelect.options[teacherSelect.selectedIndex];
            if (selectedTeacher && selectedTeacher.hidden) {
                teacherSelect.value = "";
            }
        }

        classSelect.addEventListener("change", applyFilter);

        const form = classSelect.closest("form");
        const changeDateInput = form?.querySelector('input[name="change_date"]');
        if (changeDateInput) {
            changeDateInput.addEventListener("change", applyFilter);
        }

        applyFilter();
    }
    function filterTeacherByClassRank(rankSelect, teacherSelect) {
        if (!rankSelect || !teacherSelect) return;

        function applyFilter() {
            const classRank = parseInt(rankSelect.value || "1");

            Array.from(teacherSelect.options).forEach(function (opt) {
                if (!opt.value) {
                    opt.hidden = false;
                    return;
                }

                const teacherRank = parseInt(opt.dataset.rank || "1");
                opt.hidden = teacherRank < classRank;
            });

            const selectedTeacher = teacherSelect.options[teacherSelect.selectedIndex];
            if (selectedTeacher && selectedTeacher.hidden) {
                teacherSelect.value = "";
            }
        }

        rankSelect.addEventListener("change", applyFilter);
        applyFilter();
    }

    const fixedScheduleForm = document.getElementById("fixed-schedule-form");
    if (fixedScheduleForm) {
        filterTeacherByClass(
            fixedScheduleForm.querySelector('select[name="class_id"]'),
            fixedScheduleForm.querySelector('select[name="teacher_id"]')
        );
    }

    const changeTeacherForm = document.getElementById("change-teacher-form");
    if (changeTeacherForm) {
        filterTeacherByClass(
            changeTeacherForm.querySelector('select[name="class_id"]'),
            changeTeacherForm.querySelector('select[name="teacher_id"]')
        );
    }

    const addClassForm = document.querySelector('form[action*="add_class"]');
    if (addClassForm) {
        filterTeacherByClassRank(
            addClassForm.querySelector('select[name="class_level_rank"]'),
            addClassForm.querySelector('select[name="teacher_id"]')
        );
    }
});
document.addEventListener("DOMContentLoaded", function () {
    function filterClassByStudentRank(rankSelect, classSelect) {
        if (!rankSelect || !classSelect) return;

        function applyFilter() {
            const studentRank = parseInt(rankSelect.value || "1");

            Array.from(classSelect.options).forEach(function (opt) {
                if (!opt.value) {
                    opt.hidden = false;
                    return;
                }

                const classRank = parseInt(opt.dataset.rank || "1");
                opt.hidden = classRank !== studentRank;
            });

            const selectedClass = classSelect.options[classSelect.selectedIndex];
            if (selectedClass && selectedClass.hidden) {
                classSelect.value = "";
            }
        }

        rankSelect.addEventListener("change", applyFilter);
        applyFilter();
    }

    const addStudentForm = document.querySelector('form[action*="add_student"]');
    if (addStudentForm) {
        filterClassByStudentRank(
            addStudentForm.querySelector('select[name="student_level_rank"]'),
            addStudentForm.querySelector('select[name="class_id"]')
        );
    }
});