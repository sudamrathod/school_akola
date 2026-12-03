# School Management

School Management System (Nursery to Grade 12) for **Frappe / ERPNext v16**, built from the
"School Management System – SRS & Development Blueprint v1.0".

## Modules
| Module | Highlights |
|---|---|
| School Setup | School, Campus, Academic Year/Term (overlap checks), Class, Division, Subject, Room, Period, Grading Scale, Document Types, Attendance Sessions, **School Settings** |
| Staff | Teacher (links to HRMS Employee & User), Teacher Allocation (drives record-level access), Teacher Attendance |
| Admissions | Student Admission with workflow *Draft → Submitted → Under Review → Approved / Rejected / Waitlisted → Enrolled*, document verification, duplicate detection, auto Student + Enrollment creation |
| Students | Student, Guardian (verification for portal access), Student Enrollment (history per year, roll no., capacity), Student Promotion, withdrawal / transfer / alumni |
| Attendance | Class-wise daily attendance per session, duplicate prevention, back-date limits, corrections via amend with reason, absence alerts, % rules configurable |
| Fees | Fee Category, Fee Structure (+ instalments), Concessions, bulk **Fee Schedule**, Fee Invoice, Fee Payment (allocation, receipts), Refund, Write Off, late fees, optional ERPNext Journal Entries |
| Examination | Exam Schedule with workflow *Scheduled → Marks Entry Open → Marks Submitted → Reviewed → Approved → Published*, subject-wise **Marks Entry Tool**, grading, pass/fail, ranks, published-result lock & revision history |
| Timetable | Class Timetable with teacher / room / class conflict detection across divisions |
| Homework | Homework (teacher allocation checked), submissions with late detection, review & scoring |
| Library | Book, Book Copy (accession), Issue / Renew / Return, limits, fines (optionally billed as Fee Invoice) |
| Transport | School Vehicle (compliance dates), Route & Stops, Transport Assignment with capacity checks |
| Portal | `/school-portal` for verified guardians & students: attendance, fees & receipts, results & report cards, homework submission, timetable, exams, library, transport |

Also included: 14 script reports, 12 print formats (Admission Form, ID Card, Fee Invoice/Receipt,
Attendance Sheet, Hall Tickets, Report Card, Bonafide, Leaving/Transfer Certificate, Library Slip,
Route List), workspace with number cards & charts, daily scheduler jobs (overdue/late fees, fee &
library reminders, vehicle compliance) and a signed, idempotent payment-gateway webhook.

## Install
```bash
bench get-app school_management /path/to/school_management   # or it is already in apps/
bench --site <site> install-app school_management
```
Then open **School Management → School Settings** and set the default school, current academic
year and policies. Roles created: School Admin, Principal, Admission Officer, School Accountant,
Teacher, Class Teacher, Librarian, Transport Manager, Guardian, Student.

## Security model
* Role permissions per DocType + record-level hooks in `permissions.py`
  (guardians/students → only verified linked students; teachers → only allocated classes).
* All critical validations are server-side in DocType controllers.
* Medical alerts are permlevel-1 fields (School Admin, Principal, Class Teacher only).

## Payment gateway webhook
`POST /api/method/school_management.api.payment_webhook` with header `X-School-Signature`
(hex HMAC-SHA256 of the body, secret in site config `school_payment_webhook_secret`).
`transaction_id` is the idempotency key.

## Tests
```bash
bench --site <test-site> set-config allow_tests true
bench --site <test-site> run-tests --app school_management
```
