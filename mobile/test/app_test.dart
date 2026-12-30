import 'package:intl/date_symbol_data_local.dart';
import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:livekit_client/livekit_client.dart' show Room;
import 'package:lisan_ai/api.dart';
import 'package:lisan_ai/i18n.dart';
import 'package:lisan_ai/main.dart';
import 'package:lisan_ai/offline.dart';
import 'package:lisan_ai/photo.dart';
import 'package:lisan_ai/screens/competitions.dart';
import 'package:lisan_ai/call_service.dart';
import 'package:lisan_ai/screens/lesson_call.dart';
import 'package:lisan_ai/screens/lesson_rating.dart';
import 'package:lisan_ai/screens/lesson_report.dart';
import 'package:lisan_ai/screens/teaching.dart';
import 'package:lisan_ai/screens/groups_messages.dart';
import 'package:lisan_ai/screens/badges_certs.dart';
import 'package:lisan_ai/screens/reviews_reports.dart';
import 'package:lisan_ai/screens/goals_access.dart';
import 'package:lisan_ai/screens/placement_duels.dart';
import 'package:lisan_ai/screens/homework_plan.dart';
import 'package:lisan_ai/ui.dart' show birr, lisanTheme;
import 'package:lisan_ai/screens/lesson_extras.dart';
import 'package:lisan_ai/screens/tutor_more.dart';
import 'package:lisan_ai/screens/tutor_ratings.dart';
import 'package:lisan_ai/screens/tutors.dart';
import 'package:lisan_ai/whiteboard.dart';
import 'package:lisan_ai/screens/listening.dart';
import 'package:lisan_ai/screens/notices.dart';
import 'package:lisan_ai/pronunciation.dart';
import 'package:lisan_ai/push.dart';
import 'package:lisan_ai/screens/classes.dart';
import 'package:lisan_ai/screens/family_week.dart';
import 'package:lisan_ai/screens/progress.dart';
import 'package:lisan_ai/screens/siltigna.dart';
import 'package:lisan_ai/session.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

final user = {
  'id': 'u1', 'email': 'sara@example.com', 'username': null, 'email_verified': true, 'roles': ['student'],
  'permissions': ['ai:chat', 'exams:take', 'bookings:create'], 'profile': {'full_name': 'Sara Ali'}, 'is_minor': false, 'guardian_status': 'none',
};

bool noticeRead = false;
bool joinedClass = false;
bool classAllowed = false;

/// A tiny fake Lisan backend. Records every request.
bool pushAvailable = true;
bool studentShares = true;
bool childShares = false;
List<Map<String, dynamic>> teachHomework = [];
bool asTeacher = false;
/// Video lessons: which call servers the fake backend has ('none', 'main' or 'both'); a lesson opening in [lessonIn].
String callServers = 'main';
bool asTutor = false;
Duration lessonIn = const Duration(minutes: 5);
Map<String, dynamic> lesson() {
  final start = DateTime.now().toUtc().add(lessonIn);
  return {
    'id': 'B1', 'role': 'student', 'status': 'accepted', 'status_reason': '', 'start_at': start.toIso8601String(), 'end_at': start.add(const Duration(hours: 1)).toIso8601String(),
    'duration_minutes': 60, 'subject': 'Mathematics', 'note': '', 'price_amount': 400, 'currency': 'ETB', 'payment_status': 'paid', 'can_pay': false, 'meeting_url': null,
    'tutor_id': 'T1', 'tutor_name': 'Selam Ahmed', 'student_name': 'Sara Ali', 'student_is_minor': false, 'needs_guardian': false, 'can_review': false, 'my_review': null,
    'report': null, 'can_report': false, 'calls_available': callServers != 'none', 'call_opens_at': start.subtract(const Duration(minutes: 10)).toIso8601String(),
    'call_closes_at': start.add(const Duration(minutes: 70)).toIso8601String(), 'joined': {'tutor': false, 'student': false},
    'series_id': null, 'series_index': 1, 'series_size': 1, 'series_waiting': 0, 'package_id': null, 'on_time_off': false, 'group_id': null, 'group_title': null, 'group_seats': 0, 'group_taken': 0, 'files': [],
    'free_cancel_until': start.subtract(const Duration(hours: 24)).toIso8601String(), 'can_move': false, 'moves_left': 2, 'move': null, 'can_report_no_show': false, 'dispute': null,
  };
}

Map<String, dynamic> groupLesson() => {'id': 'G1', 'tutor_id': 'T1', 'tutor_name': 'Selam Ahmed', 'title': 'Fractions together', 'description': 'Bring paper.', 'subject': 'Mathematics',
      'start_at': '2027-01-10T09:00:00Z', 'end_at': '2027-01-10T10:00:00Z', 'duration_minutes': 60, 'seats': 4, 'seats_left': 2, 'price_amount': 150, 'currency': 'ETB',
      'full_price': 400, 'audience': 'adults', 'status': 'open', 'my_booking_id': null};

bool withGift = false;

Map<String, dynamic> homework({Map<String, dynamic>? mine, List<Map<String, dynamic>> subs = const []}) => {
      'id': 'H1', 'title': 'Fractions page 12', 'instructions': 'Questions 1 to 5.', 'due_at': '2027-01-05T15:00:00Z', 'created_at': '2026-12-28T10:00:00Z',
      'subject': 'Mathematics', 'tutor_name': 'Selam Ahmed', 'lesson_start': '2026-12-28T09:00:00Z', 'booking_id': 'B1', 'for_group': false, 'overdue': false,
      'can_submit': mine?['marked_at'] == null, 'mine': mine, 'submissions': subs, 'seats': 1};

Map<String, dynamic> handIn({bool marked = false}) => {'id': 'HS1', 'student_name': 'Sara', 'text': 'My answers', 'file_name': null, 'submitted_at': '2026-12-29T10:00:00Z',
      'late': false, 'score': marked ? 85 : null, 'feedback': marked ? 'Good work' : '', 'marked_at': marked ? '2026-12-29T12:00:00Z' : null};

Map<String, dynamic> thread() => {'id': 'M1', 'role': 'user', 'tutor_id': 'T1', 'tutor_name': 'Selam Ahmed', 'other_name': 'Selam Ahmed', 'child_name': null,
      'last_message': 'Do you teach algebra?', 'last_message_at': '2026-12-21T09:00:00Z', 'last_from_me': true, 'unread': 1, 'blocked': false, 'blocked_by_me': false,
      'reported': false, 'can_send': true,
      'messages': [{'id': 'x1', 'mine': true, 'sender': 'user', 'body': 'Do you teach algebra?', 'created_at': '2026-12-21T09:00:00Z'},
                   {'id': 'x0', 'mine': false, 'sender': 'tutor', 'body': 'Yes, every evening.', 'created_at': '2026-12-21T09:30:00Z'}]};

var reviewQueue = <Map<String, dynamic>>[];
Map<String, dynamic> reviewCard(String id, String front) => {'id': id, 'language': front == 'harvest' ? 'en' : 'am', 'source': 'own', 'front': front,
      'back': front == 'harvest' ? 'gathering crops' : 'house', 'example': '', 'due_at': '2026-12-30T10:00:00Z', 'interval_days': 0.0, 'reps': 0, 'lapses': 0,
      'learned': false, 'has_audio': false};

Map<String, dynamic> goalNow = {};
Map<String, dynamic> emptyGoal() => {'kind': null, 'target': 0, 'progress': 0, 'reached': false, 'week_start': '2026-12-28', 'days_left': 5,
    'set_by_parent': false, 'freeze_available': true, 'freeze_used_this_month': false, 'current_streak': 0};

MockClient fakeBackend(List<http.Request> seen) => MockClient((req) async {
      seen.add(req);
      final auth = req.headers['Authorization'];
      json(Object body, [int code = 200]) => http.Response(jsonEncode(body), code, headers: {'content-type': 'application/json'});
      switch (req.url.path) {
        case '/api/v1/auth/login':
          final b = jsonDecode(req.body);
          if (b['client'] != 'mobile') return json({'detail': 'mobile only'}, 400);
          if (b['password'] != 'right-password') return json({'detail': 'Email/username or password is wrong.'}, 401);
          return json({'user': asTeacher ? {...user, 'roles': ['school_teacher'], 'permissions': ['classes:teach']} : user, 'csrf_token': 'c', 'access_token': 'tok-123'});
        case '/api/v1/auth/me':
          return auth == 'Bearer tok-123' ? json({'user': user, 'csrf_token': 'c'}) : json({'detail': 'Please sign in.'}, 401);
        case '/api/v1/membership/me':
          return json({'me': {'plan_name': 'Free', 'ai_used_today': 3, 'ai_limit_today': 20}, 'children': [], 'can_buy_for_self': true, 'history': []});
        case '/api/v1/competitions':
          return json([
            {'id': 'C1', 'title': 'Maths Challenge', 'category': 'math', 'description': 'Grade 7 maths.', 'rules': '', 'grade_min': 6, 'grade_max': 8,
             'starts_at': '2026-12-10T08:00:00Z', 'ends_at': '2026-12-10T10:00:00Z', 'phase': 'open', 'status': 'published', 'questions': 3, 'max_score': 4,
             'time_limit_minutes': 30, 'entrants': 12, 'results_published': false, 'registered': false, 'show_name': false, 'my_attempt_id': null, 'my_attempt_status': null},
            {'id': 'C2', 'title': 'English Cup', 'category': 'english', 'description': '', 'rules': '', 'grade_min': 1, 'grade_max': 12,
             'starts_at': '2026-11-01T08:00:00Z', 'ends_at': '2026-11-01T10:00:00Z', 'phase': 'closed', 'status': 'published', 'questions': 5, 'max_score': 5,
             'time_limit_minutes': null, 'entrants': 40, 'results_published': true, 'registered': true, 'show_name': true, 'my_attempt_id': 'A9', 'my_attempt_status': 'submitted'},
          ]);
        case '/api/v1/competitions/C1/register':
          return json({'id': 'C1'});
        case '/api/v1/ai/practice/listening':
          return json({'id': 'L1', 'title': 'At the market', 'passage': 'Hana goes to the market on Saturday.', 'ai_generated': true, 'questions': [
            {'question': 'When does Hana go?', 'options': ['Friday', 'Saturday', 'Sunday']},
            {'question': 'Where does she go?', 'options': ['School', 'Market', 'Home']},
            {'question': 'Who goes?', 'options': ['Hana', 'Abel', 'Sara']},
          ]});
        case '/api/v1/ai/practice/L1/listening-answer':
          final c = (jsonDecode(req.body)['choices'] as List).cast<String>();
          final ans = ['Saturday', 'Market', 'Hana'];
          final results = [for (var i = 0; i < 3; i++) {'question': 'q', 'choice': c[i], 'correct': c[i] == ans[i], 'answer': ans[i], 'explanation': 'Because the story says so.'}];
          return json({'score': results.where((r) => r['correct'] == true).length, 'total': 3, 'results': results, 'passage': 'Hana goes to the market on Saturday.'});
        case '/api/v1/users/u1/photo':
          if (auth != 'Bearer tok-123') return json({'detail': 'No photo.'}, 404);
          return http.Response.bytes(base64Decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg=='), 200,
              headers: {'content-type': 'image/png'});
        case '/api/v1/achievements/me':
          return json({'time_zone': 'Africa/Addis_Ababa', 'current_streak': 3, 'longest_streak': 5, 'active_today': false, 'last_active_day': '2026-12-09',
              'week': [false, false, false, true, true, true, false], 'earned_count': 1,
              'badges': [
                {'key': 'streak_3', 'title': '3-day streak', 'description': 'Learn 3 days in a row.', 'icon': 'flame', 'target': 3, 'progress': 3, 'earned': true, 'earned_at': '2026-12-08T06:00:00Z'},
                {'key': 'practice_10', 'title': 'Practice habit', 'description': 'Finish 10 practice sets.', 'icon': 'practice', 'target': 10, 'progress': 4, 'earned': false, 'earned_at': null},
              ]});
        case '/api/v1/family/weekly':
          return json({'children': [
            {'id': 'K1', 'name': 'Abel K', 'period_start': '2026-12-14', 'period_end': '2026-12-20',
             'this_week': {'days_active': 4, 'ai_messages': 12, 'practice_sets': 3, 'exams_finished': 2, 'exam_average_percent': 80, 'lessons_completed': 0},
             'last_week': {'days_active': 2, 'ai_messages': 15, 'practice_sets': 3, 'exams_finished': 0, 'exam_average_percent': null, 'lessons_completed': 0},
             'activity': [for (var i = 0; i < 7; i++) {'date': '2026-12-${14 + i}', 'ai_messages': i % 3, 'practice_sets': 0, 'exams': 0}],
             'streak': 3, 'active_today': true, 'strongest': null, 'needs_practice': null,
             'homework': [{'class_name': 'Grade 3', 'title': 'Grade 3 Maths quiz', 'due_at': null, 'status': 'done', 'best_percent': 90, 'late': false}],
             'waiting': {'class_requests': classAllowed ? 0 : 1, 'lesson_approvals': 1},
             'tutor_lessons': [{'id': 'L1', 'subject': 'Mathematics', 'start_at': '2026-12-18T09:00:00Z', 'duration_minutes': 60, 'status': 'completed', 'tutor_name': 'Selam Ahmed',
                                'report': {'covered': 'Fractions', 'homework': 'Page 42', 'how_it_went': 'doing_well'}, 'rating': null, 'can_rate': true}]},
          ]});
        case '/api/v1/classes/guardian-requests':
          return json(classAllowed ? [] : [{'membership_id': 'M1', 'child': 'Abel K', 'class_name': 'Grade 3', 'teacher': 'Ato Kebede', 'grade_subject': null, 'asked_at': '2026-12-20T08:00:00+00:00'}]);
        case '/api/v1/classes/memberships/M1/guardian':
          classAllowed = true;
          return json({'status': 'active'});
        case '/api/v1/classes/join':
          final code = (jsonDecode(req.body) as Map)['code'];
          if (code != 'ABC234') return json({'detail': 'No open class has this code. Please check it with your teacher.'}, 404);
          joinedClass = true;
          return json({'status': 'active', 'class_name': 'Grade 7 A'});
        case '/api/v1/classes/teaching':
          return json([{'id': 'T1', 'name': 'Grade 7 A', 'status': 'active', 'join_code': 'ABC234', 'grade_subject': {'id': 'GS1', 'grade': 7, 'subject': 'Mathematics'}, 'students': 2, 'waiting': 0, 'homework': teachHomework.length, 'created_at': '2026-12-01T08:00:00Z'}]);
        case '/api/v1/classes/T1':
          return json({'id': 'T1', 'name': 'Grade 7 A', 'status': 'active', 'join_code': 'ABC234', 'grade_subject': null, 'students': 2, 'waiting': 0, 'homework': teachHomework.length, 'created_at': '2026-12-01T08:00:00Z',
            'students_list': [
              {'student_id': 'S1', 'name': 'Hana Good', 'status': 'active', 'joined_at': '2026-12-01T08:00:00Z'},
              {'student_id': 'S2', 'name': 'Abel Away', 'status': 'active', 'joined_at': '2026-12-01T08:00:00Z'},
            ],
            'homework_list': teachHomework});
        case '/api/v1/classes/T1/report':
          return json({'class_id': 'T1', 'name': 'Grade 7 A', 'generated_at': '2026-12-28T08:00:00Z', 'period_days': 7, 'low_score': 50,
            'summary': {'students': 2, 'homework_set': 1, 'completion_percent': 50, 'average_percent': 75, 'needs_help': 1, 'active_this_week': 1, 'sharing_week': 2},
            'students': [
              {'student_id': 'S2', 'name': 'Abel Away', 'needs_help': ['missing', 'inactive'], 'homework_done': 0, 'homework_missing': 1, 'homework_late': 0, 'homework_average_percent': null,
               'shares_week': true, 'days_active_7': 0, 'last_active': null, 'subject_practice_7': 0, 'subject_average_7': null},
              {'student_id': 'S1', 'name': 'Hana Good', 'needs_help': [], 'homework_done': 1, 'homework_missing': 0, 'homework_late': 0, 'homework_average_percent': 75,
               'shares_week': true, 'days_active_7': 3, 'last_active': '2026-12-27', 'subject_practice_7': 2, 'subject_average_7': 80},
            ],
            'homework': [for (final h in teachHomework) {'id': h['id'], 'title': h['title'], 'due_at': h['due_at'], 'done': 1, 'missing': 1, 'late': 0, 'average_percent': 75}]});
        case '/api/v1/classes/T1/homework-options':
          return json({'assessments': [{'id': 'A1', 'title': 'Grade 7 Maths quiz', 'kind': 'quiz'}], 'chapters': []});
        case '/api/v1/classes/T1/homework':
          final b = jsonDecode(req.body) as Map;
          final h = {'id': 'H${teachHomework.length + 1}', 'title': 'Grade 7 Maths quiz', 'kind': b['kind'], 'assessment_id': b['target_id'], 'chapter_id': null,
                     'instructions': b['instructions'], 'due_at': b['due_at'], 'created_at': '2026-12-28T08:00:00Z'};
          teachHomework.add(h);
          return json(h);
        case '/api/v1/classes/T1/homework/H1':
          teachHomework.removeWhere((h) => h['id'] == 'H1');
          return json({'deleted': true});
        case '/api/v1/classes/guardian-classes':
          return json(classAllowed ? [{'membership_id': 'M1', 'child': 'Abel K', 'class_name': 'Grade 3', 'teacher': 'Ato Kebede', 'grade_subject': null, 'shares_week': childShares}] : []);
        case '/api/v1/classes/memberships/M1/sharing':
          childShares = (jsonDecode(req.body) as Map)['share'] == true;
          return json({'shares_week': childShares});
        case '/api/v1/classes/memberships/MS1/sharing':
          studentShares = (jsonDecode(req.body) as Map)['share'] == true;
          return json({'shares_week': studentShares});
        case '/api/v1/classes/me':
          return json({'waiting_for_guardian': [], 'classes': joinedClass ? [
            {'id': 'C1', 'name': 'Grade 7 A', 'teacher': 'Ato Kebede', 'grade_subject': null, 'membership_id': 'MS1', 'shares_week': studentShares, 'can_share': true, 'can_stop': studentShares, 'homework': [
              {'id': 'H1', 'title': 'Grade 7 Maths quiz', 'kind': 'assessment', 'instructions': 'Do all questions.', 'due_at': '2026-12-22T09:00:00+00:00',
               'status': 'done', 'best_percent': 75, 'late': false},
              {'id': 'H2', 'title': 'Practice: Fractions', 'kind': 'chapter_practice', 'instructions': '', 'due_at': null, 'status': 'not_started', 'best_percent': null, 'late': false},
            ]},
          ] : []});
        case '/api/v1/siltigna/prompts':
          return json({'topics': ['greetings', 'family'], 'items': [
            {'key': 'greet_hello', 'topic': 'greetings', 'english': 'Hello', 'amharic': 'ሰላም', 'status': 'needed', 'answered_by_me': false},
            {'key': 'greet_thanks', 'topic': 'greetings', 'english': 'Thank you.', 'amharic': 'አመሰግናለሁ።', 'status': 'done', 'answered_by_me': false},
            {'key': 'fam_mother', 'topic': 'family', 'english': 'mother', 'amharic': 'እናት', 'status': 'waiting', 'answered_by_me': false},
          ]});
        case '/api/v1/siltigna/suggestions':
          return json({'id': 'S1', 'message': 'Thank you! A reviewer will check your suggestion.'}, 201);
        case '/api/v1/siltigna/entries/E1/audio-link':
          return json({'path': '/siltigna/audio/E1?exp=1&sig=abc'});
        case '/api/v1/siltigna/topics':
          return json([{'topic': 'greetings', 'count': 1}]);
        case '/api/v1/siltigna/flashcards':
          final topic = req.url.queryParameters['topic'];
          return json([
            {'id': 'E1', 'siltigna_text': topic == 'greetings' ? 'SIL-HELLO' : 'SIL-ANY', 'amharic_text': 'ሰላም', 'english_text': null, 'source_title': 'Community contributions (native speakers)', 'topic': topic, 'has_audio': topic == 'greetings'},
          ]);
        case '/api/v1/siltigna/guide':
          return json({'facts': ['Siltigna has 5 short and 5 long vowels.'], 'vowel_orders': [{'order': '4th (a)', 'example_letter': 'ላ', 'reads_as': 'aa (long)', 'examples': [['ጋራሽ', 'gaaraaš', 'your (f.) house']]}],
              'attribution': {'text': 'Adapted from Wikipedia', 'url': 'https://en.wikipedia.org/wiki/Silt%CA%BCe_language', 'license': 'CC BY-SA 4.0'}});
        case '/api/v1/activity/offline-days':
          final days = (jsonDecode(req.body)['days'] as List);
          return json({'recorded': days.length, 'ignored': 0});
        case '/api/v1/school/chapters/CH1':
          return json({'id': 'CH1', 'title': 'Fractions', 'number': 3, 'pages': [], 'sections': []});
        case '/api/v1/notices':
          return json({'unread': noticeRead ? 0 : 1, 'items': [
            {'id': 'N1', 'kind': 'lesson', 'key': 'lesson.declined', 'title': 'Lesson update', 'body': 'Your {subject} lesson request for {when} was declined by the tutor.',
             'params': {'subject': 'Mathematics', 'when': '2026-12-22T09:00:00+00:00'}, 'note': 'I am away that week.', 'link': 'bookings',
             'created_at': '2026-12-19T08:00:00+00:00', 'read': noticeRead},
          ]});
        case '/api/v1/push/status':
          return json({'available': pushAvailable, 'phones': 0});
        case '/api/v1/push/devices':
        case '/api/v1/push/devices/remove':
          return json({'ok': true});
        case '/api/v1/notices/read':
          noticeRead = true;
          return json({'unread': 0});
        case '/api/v1/me/profile':
          final b = jsonDecode(req.body) as Map;
          user['profile'] = <String, dynamic>{...(user['profile'] as Map), ...b};
          return json(user);
        case '/api/v1/bookings':
          if (asTutor) {
            return json([
              {...lesson(), 'id': 'R1', 'role': 'tutor', 'status': 'requested', 'payment_status': 'not_required', 'student_name': 'Hana', 'subject': 'Physics', 'calls_available': false},
              {...lesson(), 'id': 'B1', 'role': 'tutor', 'student_name': 'Sara'},
              {...lesson(), 'id': 'P1', 'role': 'tutor', 'status': 'completed', 'student_name': 'Abel', 'can_report': true,
               'start_at': '2026-12-20T09:00:00Z', 'end_at': '2026-12-20T10:00:00Z'},
            ]);
          }
          return json([lesson()]);
        case '/api/v1/bookings/P1/report':
          final body = jsonDecode(req.body) as Map;
          return json({...lesson(), 'id': 'P1', 'role': 'tutor', 'report': {...body, 'updated_at': '2026-12-28T10:00:00Z'}});
        case '/api/v1/tutors':
          final free = req.url.queryParameters['free_week'] == 'true';
          return json([
            {'id': 'T1', 'name': 'Selam Ahmed', 'headline': 'Maths', 'bio': '', 'subjects': ['Mathematics'], 'languages': ['en'], 'grades': [], 'hourly_rate': 400,
             'currency': 'ETB', 'time_zone': 'UTC', 'teaches_minors': true, 'rating': 4.5, 'reviews': 2, 'lessons_completed': 3,
             'next_open': free ? '2026-12-30T09:00:00Z' : null,
             'badges': [{'key': 'id_checked', 'label': 'ID checked', 'detail': ''}, {'key': 'qualification', 'label': 'Qualification checked', 'detail': 'BEd Mathematics'}],
             'years_experience': 6, 'promo': {'kind': 'first_discount', 'percent': 20}},
          ]);
        case '/api/v1/placement/subjects':
          return json([{'id': 'S1', 'name': 'Mathematics', 'grades': [6, 7]}]);
        case '/api/v1/placement':
          return json({'id': 'P1', 'subject': 'Mathematics', 'status': 'in_progress', 'answered': 0, 'max_questions': 12, 'start_grade': 6,
            'question': {'id': 'PQ1', 'kind': 'true_false', 'stem': 'Seven is prime.', 'options': [], 'language': 'en'}});
        case '/api/v1/placement/P1/answer':
          return json({'id': 'P1', 'subject': 'Mathematics', 'status': 'done', 'answered': 1, 'max_questions': 12, 'start_grade': 6, 'result_grade': 7, 'question': null});
        case '/api/v1/exams/chapters/CH1/practice':
          return json({'id': 'AT9', 'title': 'Practice — Fractions', 'status': 'in_progress', 'questions': [
            {'id': 'OQ1', 'kind': 'true_false', 'stem': 'Half is 1/2.', 'options': [], 'language': 'en'}]});
        case '/api/v1/exams/attempts/AT9/offline-submit':
          return json({'id': 'AT9', 'title': 'Practice — Fractions', 'status': 'submitted', 'score': 1, 'max_score': 1, 'questions': []});
        case '/api/v1/duels/D1/start':
          return json({'id': 'D1', 'items': [{'id': 'DQ1', 'kind': 'true_false', 'stem': 'Ten is even.', 'options': [], 'language': 'en'}]});
        case '/api/v1/duels/D1/finish':
          return json({'id': 'D1', 'status': 'done', 'other': 'Abel', 'my_score': 1, 'other_score': 0, 'questions': 1, 'result': 'win', 'review': [
            {'id': 'DQ1', 'stem': 'Ten is even.', 'is_correct': true, 'correct_answer': 'True'}]});
        case '/api/v1/goals/me':
          if (req.method == 'PUT') {
            final b = jsonDecode(req.body) as Map;
            goalNow = {...goalNow, 'kind': b['kind'], 'target': b['target'], 'progress': 1};
          }
          return json(goalNow);
        case '/api/v1/goals/freeze':
          goalNow = {...goalNow, 'freeze_available': false, 'freeze_used_this_month': true, 'current_streak': 5};
          return json(goalNow);
        case '/api/v1/classes/K1/board':
          return json({'on': true, 'week_start': '2026-12-28', 'my_place': 1, 'rows': [
            {'place': 1, 'name': 'Sara', 'me': true, 'points': 25, 'days': 2, 'exercises': 1, 'words': 0},
            {'place': 2, 'name': 'Abel', 'me': false, 'points': 10, 'days': 1, 'exercises': 0, 'words': 0},
          ]});
        case '/api/v1/reviews/summary':
          return json({'due': reviewQueue.length, 'total': 2, 'learned': 0});
        case '/api/v1/reviews/due':
          return json(reviewQueue);
        case '/api/v1/reviews/cards':
          if (req.method == 'POST') return json({...reviewCard('R9', jsonDecode(req.body)['front'] as String? ?? 'x')}, 201);
          return json([reviewCard('R1', 'ቤት'), reviewCard('R2', 'harvest')]);
        case '/api/v1/reviews/cards/R1/grade':
          reviewQueue.removeWhere((c) => c['id'] == 'R1');
          return json(reviewCard('R1', 'ቤት'));
        case '/api/v1/bookings/monthly-reports':
          return json([{'id': 'MR1', 'month': '2026-11', 'lessons': 3, 'progress': 'Reads short stories with confidence.', 'next_steps': 'Practise long vowels.',
                        'tutor_name': 'Hana T', 'student_name': 'Sara', 'updated_at': '2026-12-02T10:00:00Z'}]);
        case '/api/v1/certificates/me':
          return json([{'code': 'ABCD-EFGH-JKLM', 'kind': 'streak', 'title': '30-day learning streak', 'detail': '', 'holder_name': 'Sara Ali',
                        'issued_at': '2026-12-20T10:00:00Z', 'revoked': false, 'streak_days': 30}]);
        case '/api/v1/bookings/B1/my-note':
          final text = (jsonDecode(req.body)['text'] as String).trim();
          return json({'text': text, 'updated_at': text.isEmpty ? null : '2026-12-29T10:00:00Z'});
        case '/api/v1/packages':
          return json([
            {'id': 'K1', 'tutor_id': 'T1', 'tutor_name': 'Selam Ahmed', 'student_name': 'Sara Ali', 'for_child': false, 'size': 5, 'duration_minutes': 60,
             'subject': 'Mathematics', 'discount_percent': 10, 'price_amount': 1800, 'currency': 'ETB', 'status': 'active', 'used': 2, 'left': 3,
             'refunded_lessons': 0, 'can_pay': false, 'can_refund': true, 'mine': true, 'created_at': '2026-12-20T10:00:00Z'},
          ]);
        case '/api/v1/packages/K1/refund':
          return json({'id': 'K1', 'status': 'refund_pending'});
        case '/api/v1/tutors/favourites':
          return json([]);
        case '/api/v1/tutors/me/time-off':
          if (req.method == 'POST') return json({'id': 'O2', 'first_day': '2027-01-05', 'last_day': '2027-01-06', 'note': '', 'waiting_requests': 0, 'confirmed_lessons': 0}, 201);
          return json([{'id': 'O1', 'first_day': '2027-01-10', 'last_day': '2027-01-12', 'note': 'Exams', 'waiting_requests': 1, 'confirmed_lessons': 0}]);
        case '/api/v1/tutors/me/time-off/O1':
          return http.Response('', 204);
        case '/api/v1/tutors/me/reviews':
          return json([
            {'id': 'V1', 'rating': 4, 'comment': 'Very clear', 'student': 'Sara', 'by_parent': false, 'created_at': '2026-12-20T10:00:00Z', 'reply': null,
             'reply_at': null, 'subject': 'Mathematics', 'lesson_at': '2026-12-20T09:00:00Z', 'hidden': false, 'can_reply': true},
            {'id': 'V2', 'rating': 5, 'comment': '', 'student': '', 'by_parent': true, 'created_at': '2026-12-19T10:00:00Z', 'reply': 'Thank you!',
             'reply_at': '2026-12-19T12:00:00Z', 'subject': 'Physics', 'lesson_at': '2026-12-19T09:00:00Z', 'hidden': false, 'can_reply': false},
          ]);
        case '/api/v1/tutors/me/reviews/V1/reply':
          return json({'id': 'V1', 'reply': (jsonDecode(req.body) as Map)['text']});
        case '/api/v1/bookings/B1/review':
        case '/api/v1/family/bookings/B1/review':
          final body = jsonDecode(req.body) as Map;
          return json({...lesson(), 'status': 'completed', 'can_review': false, 'my_review': body}, 201);
        case '/api/v1/bookings/S1/accept-series':
          return json({'done': 2, 'left': 1, 'message': 'Accepted 2 lessons. 1 clash with lessons you already accepted, so they are still waiting.'});
        case '/api/v1/bookings/R1/accept':
          return json({...lesson(), 'id': 'R1', 'role': 'tutor', 'status': 'accepted'});
        case '/api/v1/payments/earnings':
          return json({'currency': 'ETB', 'platform_fee_percent': 25, 'pending_cents': 30000, 'available_cents': 120000, 'requested_cents': 0, 'paid_out_cents': 0,
                       'min_payout_cents': 10000, 'account': {'method': 'telebirr', 'bank_name': '', 'account_name': 'Selam Ahmed', 'account_last4': '4417'},
                       'lines': [{'booking_id': 'B0', 'subject': 'Mathematics', 'start_at': '2026-12-20T09:00:00Z', 'booking_status': 'completed', 'amount_cents': 40000, 'platform_fee_cents': 10000, 'tutor_amount_cents': 30000}],
                       'payouts': []});
        case '/api/v1/payments/payouts':
          return json({'id': 'P1', 'amount_cents': (jsonDecode(req.body) as Map)['amount_cents'], 'status': 'requested'}, 201);
        case '/api/v1/bookings/B1/call':
          if (callServers == 'none') return json({'detail': 'Video lessons are not available yet. Use the meeting link from your tutor, if there is one.'}, 503);
          final backup = (jsonDecode(req.body) as Map)['backup'] == true;
          if (backup && callServers != 'both') return json({'detail': "The video server can't be reached right now. Please try again in a minute."}, 503);
          return json({'url': backup ? 'wss://backup.example.com' : 'wss://call.example.com', 'token': backup ? 'pass-backup' : 'pass-main', 'room': 'lisan-lesson-B1',
                       'expires_at': DateTime.now().toUtc().add(const Duration(hours: 1)).toIso8601String(), 'role': 'student', 'server': backup ? 'backup' : 'primary',
                       'has_backup': callServers == 'both', 'subject': 'Mathematics', 'tutor_name': 'Selam Ahmed', 'student_name': 'Sara Ali'});
        case '/api/v1/groups':
          return json([groupLesson()]);
        case '/api/v1/groups/G1/join':
          return json({'booking_id': 'S1', 'status': 'accepted', 'payment_status': 'awaiting_payment'}, 201);
        case '/api/v1/tutors/me/groups':
          return json([{...groupLesson(), 'status_reason': '', 'students': [{'booking_id': 'S1', 'name': 'Sara', 'is_minor': false, 'status': 'accepted', 'payment_status': 'paid'}],
                        'room_booking_id': null, 'can_cancel': true, 'can_complete': false, 'can_report': false, 'report': null, 'seats_left': 3}]);
        case '/api/v1/tutors/me/groups/G1/cancel':
          return json({...groupLesson(), 'status': 'cancelled'});
        case '/api/v1/discounts/check':
          final code = (jsonDecode(req.body) as Map)['code'];
          return code == 'WELCOME20' ? json({'code': 'WELCOME20', 'percent': 20}) : json({'detail': "This discount code doesn't exist or isn't active."}, 404);
        case '/api/v1/payments/bookings/B1/checkout':
          return json({'id': 'PAY1', 'checkout_url': 'https://checkout.chapa.co/x'}, 201);
        case '/api/v1/messages':
          return json([thread()]);
        case '/api/v1/messages/M1':
          if (req.method == 'POST') return json({...thread(), 'messages': [...thread()['messages'] as List, {'id': 'x2', 'mine': true, 'sender': 'user', 'body': (jsonDecode(req.body) as Map)['body'], 'created_at': '2026-12-21T10:00:00Z'}]}, 201);
          return json(thread());
        case '/api/v1/tutors/T1/messages':
          return json(thread(), 201);
        case '/api/v1/calendar/feed':
          return json({'active': true, 'created_at': '2026-12-21T10:00:00Z', 'last_used_at': null, 'url': 'https://api.example.com/api/v1/calendar/abc.ics',
                       'webcal_url': 'webcal://api.example.com/api/v1/calendar/abc.ics', 'google_url': 'https://calendar.google.com/calendar/r?cid=webcal'});
        case '/api/v1/messages/unread':
          return json({'count': 2});
        case '/api/v1/lesson-files/F1':
          return http.Response.bytes(base64Decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg=='), 200,
              headers: {'content-type': 'image/png'});
        case '/api/v1/tutors/me/extra-times':
          if (req.method == 'POST') return json({'id': 'X2', 'start_at': '2027-01-09T09:00:00Z', 'end_at': '2027-01-09T11:00:00Z', 'booked': 0}, 201);
          return json([{'id': 'X1', 'start_at': '2027-01-09T09:00:00Z', 'end_at': '2027-01-09T11:00:00Z', 'booked': 1}]);
        case '/api/v1/tutors/me/extra-times/X1':
          return http.Response('', 204);
        case '/api/v1/tutors/me/groups/G1/files':
          return json([]);
        case '/api/v1/referrals/me':
          return json({'code': 'K7M2Q9PX', 'link': 'https://lisan.example/signup?ref=K7M2Q9PX', 'invited': 3, 'rewarded': 1, 'reward_percent': 10,
                       'rewards': [{'code': 'THANKS-ABC234', 'percent': 10, 'ends_at': '2027-03-01T00:00:00Z', 'used': false, 'expired': false}]});
        case '/api/v1/bookings/B1/homework':
          return json([homework()]);
        case '/api/v1/bookings/R1/homework':
          return json([homework(subs: [handIn()])]);
        case '/api/v1/homework/H1/submission':
          return json(homework(mine: handIn()));
        case '/api/v1/homework/H1/submissions/HS1/mark':
          return json(homework(subs: [handIn(marked: true)]));
        case '/api/v1/bookings/B1/move/MV1/accept':
          return json({...lesson(), 'start_at': '2027-01-07T09:00:00Z'});
        case '/api/v1/bookings/B1/no-show':
          return json({...lesson(), 'status': 'cancelled', 'payment_status': 'refund_pending'});
        case '/api/v1/payments/earnings/months':
          return json({'currency': 'ETB', 'years': [2026], 'months': [
            {'month': '2026-11', 'lessons': 0, 'paid_cents': 0, 'platform_fee_cents': 0, 'earned_cents': 0, 'upcoming_cents': 0, 'paid_out_cents': 0},
            {'month': '2026-12', 'lessons': 2, 'paid_cents': 80000, 'platform_fee_cents': 20000, 'earned_cents': 60000, 'upcoming_cents': 30000, 'paid_out_cents': 0}]});
        case '/api/v1/study-plan':
          if (req.method == 'PUT') return json({'plan': null, 'reminder': {'on': true, 'hour': 17}});
          return json({'plan': {'exam_name': 'Grade 8 national exam', 'exam_date': '2027-02-01', 'grade_subject_ids': ['GS1'], 'subjects': [{'grade_subject_id': 'GS1', 'grade': 8, 'subject': 'Mathematics'}],
                                'minutes_per_day': 30, 'days': '01234', 'tasks_per_day': 2, 'created_at': '2026-12-20T09:00:00Z'},
                       'reminder': {'on': true, 'hour': 17}, 'today': '2026-12-29', 'study_day': true, 'pending': 1, 'days_left': 34, 'no_material': false, 'practised_chapters': 3, 'chapters': 9,
                       'tasks': [{'kind': 'practice', 'id': 'CH1', 'title': 'Whole Numbers', 'subject': 'Mathematics', 'grade': 8, 'percent': 80, 'done': true},
                                 {'kind': 'practice', 'id': 'CH2', 'title': 'Fractions', 'subject': 'Mathematics', 'grade': 8, 'reason': 'weak', 'last_percent': 40, 'done': false}],
                       'week': [for (final (i, d) in ['2026-12-28', '2026-12-29', '2026-12-30', '2026-12-31', '2027-01-01', '2027-01-02', '2027-01-03'].indexed)
                         {'date': d, 'study_day': i < 5, 'planned': i < 5 ? 2 : 0, 'done': i == 1 ? 1 : 0}]});
        case '/api/v1/exams/chapters/CH2/practice':
          return json({'id': 'A1'}, 201);
        case '/api/v1/gifts':
          if (!withGift) return json({'bought': [], 'balance_cents': 0, 'mine': []});
          return json({'bought': [], 'balance_cents': 50000, 'mine': [
            {'id': 'GC1', 'code': 'GIFT-ABCDEFGHJK', 'amount_cents': 50000, 'balance_cents': 50000, 'recipient_name': 'Sara', 'message': '', 'status': 'active',
             'claimed': true, 'expires_at': '2027-12-29T00:00:00Z', 'created_at': '2026-12-29T00:00:00Z'}]});
        case '/api/v1/groups/G1/waitlist':
          return json({...groupLesson(), 'seats_left': 0, 'waiting': 1, 'my_waitlist_place': req.method == 'POST' ? 1 : null});
        case '/api/v1/bookings/R1/dispute':
          return json({...lesson(), 'id': 'R1', 'role': 'tutor', 'status': 'cancelled', 'dispute': {'status': 'open', 'created_at': '2026-12-29T10:00:00Z', 'decision_note': ''}}, 201);
        case '/api/v1/auth/logout':
          return http.Response('', 204);
      }
      return json({'detail': 'not found'}, 404);
    });

/// The fake backend, with a switch to cut the internet.
class Line {
  bool down = false;
}

MockClient switchable(Line line, List<http.Request> seen) {
  final up = fakeBackend(seen);
  return MockClient((req) async {
    if (line.down) throw const SocketException('no internet');
    final copy = http.Request(req.method, req.url)
      ..headers.addAll(req.headers)
      ..bodyBytes = req.bodyBytes;
    return http.Response.fromStream(await up.send(copy));
  });
}

void main() {
  setUp(() {
    final dir = Directory.systemTemp.createTempSync('lisan_offline_test');
    OfflineStore.folder = () async => dir;
    OfflineStore.instance.resetForTest();
    FlutterSecureStorage.setMockInitialValues({});
    Lang.instance.reset();
    (user['profile'] as Map).remove('preferred_language');
    for (final k in ['study_reminder', 'study_reminder_hour', 'study_reminder_email']) {
      (user['profile'] as Map).remove(k);
    }
    noticeRead = false;
    joinedClass = false;
    classAllowed = false;
  });

  test('login uses the mobile client, stores the token and sends it as Bearer', () async {
    final seen = <http.Request>[];
    final api = Api(client: fakeBackend(seen));
    await api.login('sara@example.com', 'right-password');
    expect(api.hasToken, isTrue);
    final me = await api.me();
    expect(me!['profile']['full_name'], 'Sara Ali');
    expect(seen.last.headers['Authorization'], 'Bearer tok-123');
    expect(seen.last.headers.containsKey('X-CSRF-Token'), isFalse);
    // The token survives an app restart (read back from secure storage).
    final again = Api(client: fakeBackend(seen));
    await again.loadToken();
    expect(again.hasToken, isTrue);
  });

  test('wrong password shows the server message and stores nothing', () async {
    final api = Api(client: fakeBackend([]));
    await expectLater(api.login('sara@example.com', 'nope'), throwsA(isA<ApiError>().having((e) => e.message, 'message', contains('wrong'))));
    expect(api.hasToken, isFalse);
  });

  test('a 401 clears the stored token; logout clears it too', () async {
    final api = Api(client: fakeBackend([]));
    await api.login('sara@example.com', 'right-password');
    await api.logout();
    expect(api.hasToken, isFalse);
    expect(await api.me(), isNull);
  });

  test('network failure gives a friendly message', () async {
    final api = Api(client: MockClient((_) async => throw Exception('offline')));
    await expectLater(api.get('/ai/status'), throwsA(isA<ApiError>().having((e) => e.message, 'message', contains('internet'))));
  });

  testWidgets('sign in → home shows the name and today’s AI usage', (tester) async {
    final session = Session(Api(client: fakeBackend([])));
    await session.start();
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
    await tester.pumpAndSettle();
    expect(find.text('Sign in'), findsOneWidget);
    await tester.tap(find.text('Sign in'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('login')), 'sara@example.com');
    await tester.enterText(find.byKey(const Key('password')), 'nope');
    await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.pumpAndSettle();
    expect(find.textContaining('wrong'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('password')), 'right-password');
    await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
    await tester.pumpAndSettle();
    expect(find.text('Selam, Sara!'), findsOneWidget);
    expect(find.text('AI used today: 3 of 20'), findsOneWidget);
    expect(find.text('AI Tutor'), findsWidgets);
  });

  testWidgets('Siltigna guide shows facts, letter forms and attribution', (tester) async {
    final session = Session(Api(client: fakeBackend([])));
    await session.api.login('sara@example.com', 'right-password');
    await session.start();
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(home: const SiltignaScreen())));
    await tester.pumpAndSettle();
    expect(find.text('•  Siltigna has 5 short and 5 long vowels.'), findsOneWidget);
    expect(find.text('ላ'), findsOneWidget);
    expect(find.textContaining('CC BY-SA 4.0'), findsOneWidget);
  });

  testWidgets('Streak and badges: streak line, earned date and progress toward the next badge', (tester) async {
    final session = Session(Api(client: fakeBackend([])));
    await session.api.login('sara@example.com', 'right-password');
    await session.start();
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session,
        child: MaterialApp(home: Scaffold(body: ListView(children: [AchievementsCard(load: () => session.api.get('/achievements/me'))])))));
    await tester.pumpAndSettle();
    expect(find.text('3 days'), findsOneWidget);
    expect(find.text('3-day streak. Learn today to keep it going.'), findsOneWidget);
    expect(find.text('Earned 2026-12-08'), findsOneWidget);
    expect(find.text('4 of 10'), findsOneWidget);
    expect(find.text('Badges · 1 of 2'), findsOneWidget);
  });

  testWidgets('Profile photo: private image loads with the token; initial when there is none', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.api.login('sara@example.com', 'right-password');
    await session.start();
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: Scaffold(body: Column(children: [
      PhotoAvatar(key: Key('with'), name: 'Sara Ali', photoUrl: '/api/v1/users/u1/photo?v=1'),
      PhotoAvatar(key: Key('without'), name: 'Sara Ali', photoUrl: null),
    ])))));
    await tester.pumpAndSettle();
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
    await tester.pump();
    final req = seen.where((r) => r.url.path == '/api/v1/users/u1/photo').toList();
    expect(req.length, 1);
    expect(req.first.headers['Authorization'], 'Bearer tok-123');
    expect(req.first.url.queryParameters['v'], '1');
    final withPhoto = tester.widget<CircleAvatar>(find.descendant(of: find.byKey(const Key('with')), matching: find.byType(CircleAvatar)));
    expect(withPhoto.backgroundImage, isA<MemoryImage>());
    expect(find.descendant(of: find.byKey(const Key('without')), matching: find.text('S')), findsOneWidget);
  });

  testWidgets('Listening: text hidden until answered, server marks answers', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.api.login('sara@example.com', 'right-password');
    await session.start();
    tester.view.physicalSize = const Size(1080, 5000);
    tester.view.devicePixelRatio = 2.5;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: ListeningScreen())));
    await tester.tap(find.byKey(const Key('start-listening')));
    await tester.pumpAndSettle();
    expect(find.text('At the market'), findsOneWidget);
    expect(find.text('Hana goes to the market on Saturday.'), findsNothing);
    final check = find.byKey(const Key('check'));
    expect(tester.widget<FilledButton>(check).onPressed, isNull);
    for (final o in ['Saturday', 'School', 'Hana']) {
      await tester.ensureVisible(find.text(o));
      await tester.tap(find.text(o));
      await tester.pump();
    }
    await tester.ensureVisible(check);
    await tester.tap(check);
    await tester.pumpAndSettle();
    expect(find.text('2 of 3 correct'), findsOneWidget);
    expect(find.text('Hana goes to the market on Saturday.'), findsOneWidget);
    final sent = seen.lastWhere((r) => r.url.path.endsWith('listening-answer'));
    expect(jsonDecode(sent.body)['choices'], ['Saturday', 'School', 'Hana']);
  });

  testWidgets('Competitions: real list from the server, register asks about showing the name', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.api.login('sara@example.com', 'right-password');
    await session.start();
    tester.view.physicalSize = const Size(1080, 4000);
    tester.view.devicePixelRatio = 2.5;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: CompetitionsScreen())));
    await tester.pumpAndSettle();
    expect(find.text('Maths Challenge'), findsOneWidget);
    expect(find.text('Open now'), findsOneWidget);
    expect(find.text('Finished'), findsOneWidget);
    expect(find.text('You have taken this competition.'), findsOneWidget);
    expect(find.text('See results'), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, 'Register'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Show my name on the results (e.g. “Sara A.”)'));
    await tester.pump();
    await tester.tap(find.widgetWithText(FilledButton, 'Register').last);
    await tester.pumpAndSettle();
    final reg = seen.lastWhere((r) => r.url.path == '/api/v1/competitions/C1/register');
    expect(jsonDecode(reg.body), {'show_name': true});
  });

  test('tr: English is the key, {name} parts are filled, unknown texts stay as they are', () {
    expect(tr('Selam, {name}!', {'name': 'Sara'}), 'Selam, Sara!');
    Lang.instance.code = 'am';
    expect(tr('Selam, {name}!', {'name': 'ሳራ'}), 'ሰላም፣ ሳራ!');
    expect(tr('A text that is not in the dictionary'), 'A text that is not in the dictionary');
    Lang.instance.code = 'ar';
    expect(tr('AI used today: {used} of {limit}', {'used': 3, 'limit': 20}), contains('3'));
    expect(Lang.instance.rtl, isTrue);
  });

  testWidgets('Arabic chosen on the welcome screen: right-to-left, Arabic sign-in and home', (tester) async {
    final session = Session(Api(client: fakeBackend([])));
    await session.start();
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('language')));
    await tester.pumpAndSettle();
    await tester.tap(find.text('العربية').last);
    await tester.pumpAndSettle();
    expect(Directionality.of(tester.element(find.byType(ListView).first)), TextDirection.rtl);
    expect(find.text('أنشئ حسابًا'), findsOneWidget);
    // The choice is kept on the phone.
    expect(await const FlutterSecureStorage().read(key: 'lisan_lang'), 'ar');
    await tester.tap(find.text('تسجيل الدخول').first);
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('login')), 'sara@example.com');
    await tester.enterText(find.byKey(const Key('password')), 'right-password');
    await tester.tap(find.byType(FilledButton));
    await tester.pumpAndSettle();
    expect(find.text('أهلًا يا Sara!'), findsOneWidget);
    expect(find.text('ماذا تريد أن تتعلّم اليوم؟'), findsOneWidget);
    expect(find.text('المعلم الذكي'), findsWidgets); // tab and tile
    expect(find.text('الباقة مجانية'), findsOneWidget);
  });

  testWidgets('Without a choice on the phone, the app follows the account language; Profile can change it', (tester) async {
    (user['profile'] as Map)['preferred_language'] = 'am';
    final session = Session(Api(client: fakeBackend([])));
    await session.api.login('sara@example.com', 'right-password');
    await session.start();
    expect(Lang.instance.code, 'am');
    expect(Lang.instance.chosen, isFalse);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
    await tester.pumpAndSettle();
    expect(find.text('ሰላም፣ Sara!'), findsOneWidget);
    await tester.tap(find.text('መገለጫ'));
    await tester.pumpAndSettle();
    expect(find.text('የመተግበሪያው ቋንቋ'), findsOneWidget);
    await tester.tap(find.byKey(const Key('lang-en')));
    await tester.pumpAndSettle();
    expect(Lang.instance.chosen, isTrue);
    expect(find.text('App language'), findsOneWidget); // still on Profile after the rebuild
    expect(await const FlutterSecureStorage().read(key: 'lisan_lang'), 'en');
  });

  testWidgets('Amharic: Siltigna asks the server for the Amharic guide; tabs in Amharic', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.api.login('sara@example.com', 'right-password');
    await session.start();
    Lang.instance.code = 'am';
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: SiltignaScreen())));
    await tester.pumpAndSettle();
    expect(seen.any((r) => r.url.path == '/api/v1/siltigna/guide' && r.url.queryParameters['lang'] == 'am'), isTrue);
    expect(find.text('ድምፆችና አጻጻፍ'), findsOneWidget);
    expect(find.text('መዝገበ ቃላት'), findsOneWidget);
    expect(find.text('ስልጥኛ እንዴት እንደሚነበብና እንደሚጻፍ'), findsOneWidget);
  });

  testWidgets('Arabic: competitions and badges show translated labels and server texts', (tester) async {
    final session = Session(Api(client: fakeBackend([])));
    await session.api.login('sara@example.com', 'right-password');
    await session.start();
    Lang.instance.code = 'ar';
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: CompetitionsScreen())));
    await tester.pumpAndSettle();
    expect(find.text('المسابقات'), findsOneWidget);
    expect(find.textContaining('الرياضيات · الصفوف 6–8'), findsOneWidget);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session,
        child: MaterialApp(home: Scaffold(body: ListView(children: [AchievementsCard(load: () => session.api.get('/achievements/me'))])))));
    await tester.pumpAndSettle();
    expect(find.text('سلسلة 3 أيام'), findsWidgets); // badge title from the server, translated
    expect(find.text('الشارات · 1 من 2'), findsOneWidget);
  });

  group('Offline learning', () {
    test('a saved chapter opens without internet; other pages still say there is no internet', () async {
      final line = Line();
      final api = Api(client: switchable(line, []));
      await api.login('sara@example.com', 'right-password');
      final online = await api.get('/school/chapters/CH1');
      line.down = true;
      expect(await api.get('/school/chapters/CH1'), online);
      expect(OfflineStore.instance.offline.value, isTrue);
      await expectLater(api.get('/ai/status'), throwsA(isA<ApiError>().having((e) => e.status, 'status', 0)));
      // Payments and tutor pages are never saved.
      expect(OfflineStore.cacheable('/payments/history'), isFalse);
      expect(OfflineStore.cacheable('/marketplace/tutors'), isFalse);
      line.down = false;
      await api.get('/school/chapters/CH1');
      expect(OfflineStore.instance.offline.value, isFalse);
    });

    test('pinned chapters stay when the store is tidied and show in the saved list', () async {
      final store = OfflineStore.instance;
      await store.put('/school/chapters/KEEP', {'id': 'KEEP'});
      await store.setPinned('/school/chapters/KEEP', true, title: 'Chapter to keep');
      for (var i = 0; i < OfflineStore.maxUnpinned + 5; i++) {
        await store.put('/school/chapters/c$i', {'id': i});
      }
      expect(await store.get('/school/chapters/c0'), isNull); // oldest unpinned copy removed
      expect((await store.get('/school/chapters/KEEP'))!.data, {'id': 'KEEP'});
      final list = await store.pinned();
      expect(list.map((p) => p.title), ['Chapter to keep']);
      await store.setPinned('/school/chapters/KEEP', false);
      expect(await store.pinned(), isEmpty);
    });

    test('days studied offline are sent once when back online, then cleared', () async {
      final seen = <http.Request>[];
      final line = Line()..down = true;
      final session = Session(Api(client: switchable(line, seen)));
      line.down = false;
      await session.login('sara@example.com', 'right-password');
      await OfflineStore.instance.studiedOfflineToday();
      await OfflineStore.instance.studiedOfflineToday(); // same day counts once
      line.down = true;
      await session.syncOffline(); // still offline: kept
      expect(await OfflineStore.instance.pendingDays(), hasLength(1));
      line.down = false;
      await session.syncOffline();
      final sent = seen.where((r) => r.url.path == '/api/v1/activity/offline-days').toList();
      expect(sent, hasLength(1));
      expect((jsonDecode(sent.single.body)['days'] as List), hasLength(1));
      expect(await OfflineStore.instance.pendingDays(), isEmpty);
    });

    test('signing out, or another person signing in, removes saved copies', () async {
      final session = Session(Api(client: fakeBackend([])));
      await session.login('sara@example.com', 'right-password');
      await session.api.get('/school/chapters/CH1');
      expect(await OfflineStore.instance.get('/school/chapters/CH1'), isNotNull);
      await OfflineStore.instance.setOwner('someone-else');
      expect(await OfflineStore.instance.get('/school/chapters/CH1'), isNull);
      await session.api.get('/school/chapters/CH1');
      await session.logout();
      expect(await OfflineStore.instance.get('/school/chapters/CH1'), isNull);
    });

    testWidgets('the offline banner shows while the phone is offline', (tester) async {
      final session = Session(Api(client: fakeBackend([])));
      await session.start();
      await session.login('sara@example.com', 'right-password');
      await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
      await tester.pump(const Duration(seconds: 1));
      expect(find.byKey(const Key('offline-banner')), findsNothing);
      OfflineStore.instance.offline.value = true;
      await tester.pump();
      expect(find.text('You are offline. Saved lessons, word cards and reports still open.'), findsOneWidget);
      OfflineStore.instance.offline.value = false;
      await tester.pump();
      expect(find.byKey(const Key('offline-banner')), findsNothing);
    });
  });

  group('Notices and reminders', () {
    testWidgets('bell shows new notices; the list fills the text and marks them read', (tester) async {
      final session = Session(Api(client: fakeBackend([])));
      await session.start();
      await session.login('sara@example.com', 'right-password');
      await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
      await tester.pump(const Duration(seconds: 1));
      await tester.tap(find.text('Home').last); // earlier tests may leave another tab open
      await tester.pump(const Duration(seconds: 1)); // a tab loads its data when first opened
      await tester.pump(const Duration(seconds: 1));
      expect(find.byTooltip('Notices, 1 new'), findsOneWidget);
      await tester.tap(find.byKey(const Key('notice-bell')));
      await tester.pump(const Duration(seconds: 1));
      await tester.pump(const Duration(seconds: 1));
      expect(find.text('Lesson update'), findsOneWidget);
      expect(find.textContaining('Your Mathematics lesson request for '), findsOneWidget);
      expect(find.textContaining('{'), findsNothing);
      expect(find.text('Message: I am away that week.'), findsOneWidget);
      expect(noticeRead, isTrue);
      await tester.pageBack();
      await tester.pump(const Duration(seconds: 1));
      expect(find.byTooltip('Notices'), findsOneWidget);
    });

    testWidgets('Amharic: notice text is translated', (tester) async {
      await Lang.instance.choose('am');
      final session = Session(Api(client: fakeBackend([])));
      await session.login('sara@example.com', 'right-password');
      await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: NoticesScreen())));
      await tester.pump(const Duration(seconds: 1));
      expect(find.text('የትምህርት መረጃ'), findsOneWidget);
      expect(find.textContaining('የMathematics ትምህርት ጥያቄ በአስጠኚው ተቀባይነት አላገኘም።'), findsOneWidget);
    });

    testWidgets('daily reminder: turn on, choose a time, email option', (tester) async {
      final seen = <http.Request>[];
      final session = Session(Api(client: fakeBackend(seen)));
      await session.login('sara@example.com', 'right-password');
      await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: StudyReminderScreen())));
      await tester.pump();
      expect(find.byKey(const Key('reminder-hour')), findsNothing);
      await tester.tap(find.byKey(const Key('reminder-switch')));
      await tester.pump(const Duration(milliseconds: 500));
      expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/me/profile').body), {'study_reminder': true});
      expect(find.byKey(const Key('reminder-hour')), findsOneWidget);
      expect(find.text('6:00 PM'), findsOneWidget);
      await tester.tap(find.byKey(const Key('reminder-email')));
      await tester.pump(const Duration(milliseconds: 500));
      expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/me/profile').body), {'study_reminder_email': true});
    });
  });

  group('Help build Siltigna', () {
    testWidgets('native speakers answer phrase requests; only the Siltigna is sent', (tester) async {
      final seen = <http.Request>[];
      final session = Session(Api(client: fakeBackend(seen)));
      await session.login('sara@example.com', 'right-password');
      await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: Scaffold(body: PhraseRequests()))));
      await tester.pump(const Duration(milliseconds: 500));
      expect(find.text('ሰላም'), findsOneWidget);
      expect(find.text('Done — thank you!'), findsOneWidget);
      expect(find.text('1 still needed'), findsOneWidget);
      await tester.enterText(find.byKey(const Key('answer-greet_hello')), 'SIL-HELLO');
      await tester.pump();
      // Sending needs the licence agreement first.
      expect(tester.widget<FilledButton>(find.byKey(const Key('send-greet_hello'))).onPressed, isNull);
      await tester.tap(find.byKey(const Key('phrase-agree')));
      await tester.pump();
      await tester.tap(find.byKey(const Key('send-greet_hello')));
      await tester.pump(const Duration(milliseconds: 500));
      final body = jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/siltigna/suggestions').body);
      expect(body, {'prompt_key': 'greet_hello', 'siltigna_text': 'SIL-HELLO', 'comment': '', 'agree_to_license': true});
      expect(find.text('Sent. A reviewer will check it.'), findsWidgets);
      await tester.tap(find.text('Family'));
      await tester.pump();
      expect(find.text('Someone answered. Waiting for a reviewer.'), findsOneWidget);
    });

    testWidgets('word cards by topic', (tester) async {
      final session = Session(Api(client: fakeBackend([])));
      await session.login('sara@example.com', 'right-password');
      await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: SiltignaScreen())));
      await tester.pump(const Duration(milliseconds: 500));
      await tester.tap(find.text('Word cards'));
      await tester.pumpAndSettle();
      expect(find.text('SIL-ANY'), findsOneWidget);
      expect(find.byKey(const Key('play-E1')), findsNothing); // no recording
      expect(find.byKey(const Key('tab-help-build')), findsNothing); // this account cannot suggest
      await tester.tap(find.text('Greetings · 1'));
      await tester.pumpAndSettle();
      expect(find.text('SIL-HELLO'), findsOneWidget);
      // Words with a reviewer's recording have a play button; the player gets the short-lived link.
      expect(find.byKey(const Key('play-E1')), findsOneWidget);
      final played = <String>[];
      playAudioUrl = (url) async => played.add(url);
      await tester.tap(find.byKey(const Key('play-E1')));
      await tester.pump(const Duration(milliseconds: 300));
      expect(played, ['http://localhost:8000/api/v1/siltigna/audio/E1?exp=1&sig=abc']);
    });
  });

  testWidgets('classes: join with a code and see homework with results', (tester) async {
    final session = Session(Api(client: fakeBackend([])));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: ClassesScreen())));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text('No classes yet'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('class-code')), 'WRONG1');
    await tester.tap(find.byKey(const Key('class-join')));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text('No open class has this code. Please check it with your teacher.'), findsOneWidget);
    await tester.pump(const Duration(seconds: 5));
    await tester.enterText(find.byKey(const Key('class-code')), 'ABC234');
    await tester.tap(find.byKey(const Key('class-join')));
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text('Teacher: Ato Kebede'), findsOneWidget);
    expect(find.text('Done · 75%'), findsOneWidget);
    expect(find.text('Do all questions.'), findsOneWidget);
    expect(find.text('Not yet'), findsOneWidget);
  });

  testWidgets('parents see this week next to last week, homework, and can allow a class', (tester) async {
    final semantics = tester.ensureSemantics();
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: Scaffold(body: SingleChildScrollView(child: FamilyWeek())))));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text('Abel K'), findsOneWidget);
    expect(find.bySemanticsLabel('Days active: 4, 2 more than last week'), findsOneWidget);
    expect(find.bySemanticsLabel('AI tutor messages: 12, 3 fewer than last week'), findsOneWidget);
    expect(find.bySemanticsLabel('Practice sets: 3, same as last week'), findsOneWidget);
    expect(find.bySemanticsLabel('3-day streak'), findsOneWidget);
    expect(find.text('Average quiz score: 80%'), findsOneWidget);
    expect(find.text('Grade 3 Maths quiz · Grade 3'), findsOneWidget);
    expect(find.text('90%'), findsOneWidget);
    expect(find.text('1 tutor lesson(s) waiting for your approval'), findsOneWidget);
    expect(find.text('Abel K wants to join “Grade 3” by Ato Kebede.'), findsOneWidget);
    await tester.tap(find.byKey(const Key('allow-M1')));
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pump(const Duration(milliseconds: 500));
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/classes/memberships/M1/guardian').body), {'decision': 'allow'});
    expect(find.text('Abel K wants to join “Grade 3” by Ato Kebede.'), findsNothing);
    semantics.dispose();
  });

  testWidgets('phone notifications: turn on, tapped push opens Notices, push while open shows its title, turn off', (tester) async {
    final fake = FakePush();
    Push.instance.client = fake;
    pushAvailable = true;
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    listenForPushes(session);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
    await tester.pump(const Duration(milliseconds: 500));

    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: PhoneNoticesScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Off'), findsOneWidget);
    // The phone says no: nothing is sent and the person is told how to allow it.
    fake.allow = false;
    await tester.tap(find.byKey(const Key('push-switch')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.textContaining('did not allow notifications'), findsOneWidget);
    expect(seen.where((r) => r.url.path == '/api/v1/push/devices'), isEmpty);
    // The phone allows it: this phone is registered with its language.
    fake.allow = true;
    await tester.pump(const Duration(seconds: 5));
    await tester.tap(find.byKey(const Key('push-switch')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/push/devices').body), {'token': 'phone-token-123456789012', 'platform': 'android', 'lang': 'en'});
    expect(find.text('On for this phone'), findsOneWidget);
    expect(await const FlutterSecureStorage().read(key: 'lisan_push_u1'), '1');

    // A tapped push opens Notices; a push while the app is open shows its title.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
    await tester.pump(const Duration(milliseconds: 500));
    fake.openedCtl.add(null);
    await tester.pump(const Duration(milliseconds: 100));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.byType(NoticesScreen), findsOneWidget);
    fake.foregroundCtl.add('Lesson update');
    await tester.pump(const Duration(milliseconds: 100));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.widgetWithText(SnackBar, 'Lesson update'), findsOneWidget);

    // Turning it off removes this phone.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: PhoneNoticesScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.tap(find.byKey(const Key('push-switch')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/push/devices/remove').body), {'token': 'phone-token-123456789012'});
    expect(fake.deleted, isTrue);
    expect(find.text('Off'), findsOneWidget);
    await tester.pump(const Duration(seconds: 5));
  });

  testWidgets('phone notifications say "not available yet" until the server has Firebase', (tester) async {
    Push.instance.client = FakePush();
    pushAvailable = false;
    final session = Session(Api(client: fakeBackend([])));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: PhoneNoticesScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Phone notifications are not available yet.'), findsOneWidget);
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('push-switch'))).onChanged, isNull);
    pushAvailable = true;
  });

  testWidgets('only the open tab loads at start; other tabs load when first opened', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.start();
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
    await tester.pump(const Duration(seconds: 1));
    await tester.tap(find.text('Home').last);
    await tester.pump(const Duration(seconds: 2));
    await tester.pumpWidget(const SizedBox.shrink());
    seen.clear();
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
    await tester.pump(const Duration(seconds: 2));
    expect(seen.where((r) => r.url.path == '/api/v1/tutors'), isEmpty);
    expect(seen.where((r) => r.url.path == '/api/v1/membership/me').length, 1);
    await tester.tap(find.text('Tutors').last);
    await tester.pump(const Duration(seconds: 2));
    expect(seen.where((r) => r.url.path == '/api/v1/tutors'), isNotEmpty);
  });

  testWidgets('students and guardians can stop or start sharing their week with a class teacher', (tester) async {
    final seen = <http.Request>[];
    joinedClass = true;
    studentShares = true;
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: ClassesScreen())));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text('Share my week with Ato Kebede'), findsOneWidget);
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('share-MS1'))).value, isTrue);
    await tester.ensureVisible(find.byKey(const Key('share-MS1')));
    await tester.tap(find.byKey(const Key('share-MS1')));
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pump(const Duration(milliseconds: 500)); // the class list loads again
    await tester.pump(const Duration(seconds: 2));
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/classes/memberships/MS1/sharing').body), {'share': false});
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('share-MS1'))).value, isFalse);

    // A guardian, on Family: their child's class, sharing off until they turn it on.
    classAllowed = true;
    childShares = false;
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: Scaffold(body: SingleChildScrollView(child: FamilyWeek())))));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text("Share Abel K's week with Ato Kebede"), findsOneWidget);
    await tester.ensureVisible(find.byKey(const Key('share-M1')));
    await tester.tap(find.byKey(const Key('share-M1')));
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pump(const Duration(milliseconds: 500));
    expect(childShares, isTrue);
    expect(tester.widget<SwitchListTile>(find.byKey(const Key('share-M1'))).value, isTrue);
  });

  testWidgets('teachers see their classes, who needs help, and set and remove homework in the app', (tester) async {
    final seen = <http.Request>[];
    teachHomework = [];
    asTeacher = true;
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('teach@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: ClassesScreen())));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text('Classes I teach'), findsOneWidget);
    expect(find.textContaining("Join your teacher's class"), findsNothing); // only teaches: no student part
    expect(seen.where((r) => r.url.path == '/api/v1/classes/me'), isEmpty);
    await tester.tap(find.byKey(const Key('teach-T1')));
    await tester.pumpAndSettle(const Duration(milliseconds: 100));
    expect(find.text('ABC234'), findsOneWidget);
    expect(find.text('Needs help: 1'), findsOneWidget);
    expect(find.text('Abel Away'), findsWidgets);
    expect(find.text('Missed homework'), findsOneWidget);
    expect(find.text('Not studied this week'), findsOneWidget);
    expect(find.bySemanticsLabel('Homework done: 50%'), findsOneWidget);

    // Set homework.
    await tester.tap(find.byKey(const Key('set-homework')));
    await tester.pumpAndSettle(const Duration(milliseconds: 100));
    await tester.tap(find.byKey(const Key('hw-target')));
    await tester.pumpAndSettle(const Duration(milliseconds: 100));
    await tester.tap(find.text('Grade 7 Maths quiz').last);
    await tester.pumpAndSettle(const Duration(milliseconds: 100));
    await tester.tap(find.byKey(const Key('hw-save')));
    await tester.pumpAndSettle(const Duration(milliseconds: 100));
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/classes/T1/homework' && r.method == 'POST').body),
        {'kind': 'assessment', 'target_id': 'A1', 'instructions': '', 'due_at': null});
    expect(find.text('Grade 7 Maths quiz'), findsWidgets); // back on the class, listed

    // Remove it again.
    await tester.ensureVisible(find.byTooltip('Remove this homework'));
    await tester.tap(find.byTooltip('Remove this homework'));
    await tester.pumpAndSettle(const Duration(milliseconds: 100));
    await tester.tap(find.text('Yes'));
    await tester.pumpAndSettle(const Duration(milliseconds: 100));
    expect(seen.any((r) => r.method == 'DELETE' && r.url.path == '/api/v1/classes/T1/homework/H1'), isTrue);
    expect(teachHomework, isEmpty);
    asTeacher = false;
  });
  testWidgets('video lessons: join button, the pass from the server, backup server, clear messages', (tester) async {
    final seen = <http.Request>[];
    final tried = <String>[];
    callServers = 'both';
    lessonIn = const Duration(minutes: 5);
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    // No real video here: the stand-in connection records the server and pass, then fails like an unreachable server.
    Future<Room> unreachable(String url, String token) async { tried.add('$url $token'); throw Exception('unreachable'); }
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(supportedLocales: const [Locale('en'), Locale('am'), Locale('ar')], localizationsDelegates: GlobalMaterialLocalizations.delegates, home: Scaffold(body: ListView(children: [BookingCard(b: lesson(), onChanged: () {})])))));
    expect(find.text('Join video lesson'), findsOneWidget);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(supportedLocales: const [Locale('en'), Locale('am'), Locale('ar')], localizationsDelegates: GlobalMaterialLocalizations.delegates, home: LessonCallScreen(b: lesson(), connect: unreachable))));
    await tester.pump();
    expect(find.textContaining('Lessons are not recorded.'), findsOneWidget);
    expect(find.text('Tutor: Selam Ahmed'), findsOneWidget);
    await tester.tap(find.widgetWithText(SwitchListTile, 'Camera on'));
    await tester.pump();
    expect(tester.widget<SwitchListTile>(find.widgetWithText(SwitchListTile, 'Camera on')).value, isFalse);
    await tester.tap(find.text('Join video lesson'));
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pump(const Duration(milliseconds: 500));
    expect(tried, ['wss://call.example.com pass-main', 'wss://backup.example.com pass-backup']); // main server first, then the backup
    expect(seen.where((r) => r.url.path == '/api/v1/bookings/B1/call').map((r) => jsonDecode(r.body)['backup']).toList(), [false, true]);
    expect(find.textContaining("We couldn't connect to the video lesson."), findsOneWidget);
    expect(find.text('Join video lesson'), findsOneWidget); // can try again

    // Without call servers the server's message is shown and nothing is tried.
    callServers = 'none';
    tried.clear();
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(supportedLocales: const [Locale('en'), Locale('am'), Locale('ar')], localizationsDelegates: GlobalMaterialLocalizations.delegates, home: LessonCallScreen(b: {...lesson(), 'calls_available': true}, connect: unreachable))));
    await tester.pump();
    await tester.tap(find.text('Join video lesson'));
    await tester.pump(const Duration(milliseconds: 500));
    expect(tried, isEmpty);
    expect(find.textContaining('Video lessons are not available yet.'), findsOneWidget);
    // And the lesson card has no join button.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(supportedLocales: const [Locale('en'), Locale('am'), Locale('ar')], localizationsDelegates: GlobalMaterialLocalizations.delegates, home: Scaffold(body: ListView(children: [BookingCard(b: lesson(), onChanged: () {})])))));
    expect(find.text('Join video lesson'), findsNothing);

    // A lesson in 3 hours: the room is not open yet.
    callServers = 'main';
    lessonIn = const Duration(hours: 3);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(supportedLocales: const [Locale('en'), Locale('am'), Locale('ar')], localizationsDelegates: GlobalMaterialLocalizations.delegates, home: LessonCallScreen(b: lesson(), connect: unreachable))));
    await tester.pump();
    expect(find.textContaining('The video room opens at'), findsOneWidget);
    expect(tester.widget<FilledButton>(find.ancestor(of: find.text('Join video lesson'), matching: find.byWidgetPredicate((w) => w is FilledButton))).onPressed, isNull);

    // Amharic.
    Lang.instance.code = 'am';
    lessonIn = const Duration(minutes: 5);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(supportedLocales: const [Locale('en'), Locale('am'), Locale('ar')], localizationsDelegates: GlobalMaterialLocalizations.delegates, home: LessonCallScreen(b: lesson(), connect: unreachable))));
    await tester.pump();
    expect(find.text('የቪዲዮ ትምህርቱን ተቀላቀል'), findsOneWidget);
    Lang.instance.reset();
  });


  test('every request says the app language, so server messages come back in it', () async {
    final seen = <http.Request>[];
    final api = Api(client: fakeBackend(seen));
    await api.login('sara@example.com', 'right-password');
    expect(seen.last.headers['X-Lisan-Lang'], 'en');
    Lang.instance.code = 'am';
    await api.get('/auth/me').catchError((_) => null);
    expect(seen.last.headers['X-Lisan-Lang'], 'am');
    Lang.instance.reset();
  });

  testWidgets('tutors: accept a request, see earnings and ask for a payout in the app', (tester) async {
    final seen = <http.Request>[];
    asTutor = true;
    callServers = 'main';
    lessonIn = const Duration(hours: 5);
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(supportedLocales: const [Locale('en'), Locale('am'), Locale('ar')],
        localizationsDelegates: GlobalMaterialLocalizations.delegates, home: const TeachingScreen())));
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text('New requests'), findsOneWidget);
    expect(find.text('Upcoming lessons'), findsOneWidget);
    expect(find.textContaining('Student: Hana'), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, 'Accept'));
    await tester.pump(const Duration(milliseconds: 500));
    await tester.pump(const Duration(milliseconds: 100)); // the list reloads after the change
    expect(seen.where((r) => r.url.path == '/api/v1/bookings/R1/accept'), hasLength(1));
    // The confirmed lesson: video room button, meeting link marked optional, cancel.
    expect(find.text('Meeting link (optional: video lessons work without one)'), findsOneWidget);
    expect(find.text('Join video lesson'), findsOneWidget);

    await tester.tap(find.text('Earnings'));
    await tester.pumpAndSettle();
    expect(find.text('1200 Birr'), findsOneWidget); // available
    expect(find.text('300 Birr'), findsWidgets);    // after lessons finish, and the lesson's share
    expect(find.textContaining('ending in 4417'), findsOneWidget);
    await tester.enterText(find.widgetWithText(TextField, 'Amount (Birr)'), '500');
    await tester.tap(find.widgetWithText(FilledButton, 'Request payout'));
    await tester.pump(const Duration(milliseconds: 500));
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/payments/payouts').body), {'amount_cents': 50000});
    asTutor = false;
    lessonIn = const Duration(minutes: 5);
  });

  test('lesson chat: contact details are held back in lessons with children (same rule as the website)', () {
    for (final t in ['call me on +251 911 234 567', '0911234567', 'see https://x.com', 'www.example.org', 'mail a.b@gmail.com']) {
      expect(blockedForChild(t), isTrue, reason: t);
    }
    for (final t in ['Page 12, question 3', '2 + 3 = 5', 'Read chapter 4 by 2027', 'x = 3.14159', 'ሰላም ነው']) {
      expect(blockedForChild(t), isFalse, reason: t);
    }
  });

  test('the "Lesson in progress" service is for Android only, and never stops a lesson', () async {
    expect(LessonKeepAlive.isAndroid(), isFalse); // tests and the web: nothing to start
    expect(await LessonKeepAlive.start(), isFalse);
    await LessonKeepAlive.stop();
    LessonKeepAlive.isAndroid = () => true; // no Android service here: it fails quietly
    expect(await LessonKeepAlive.start(), isFalse);
    LessonKeepAlive.isAndroid = () => false;
  });

  test('whiteboard: the same rules as the website (own undo, tutor clears, state for newcomers)', () {
    const tutor = 'tutor:u1', student = 'student:u2';
    Map<String, dynamic> stroke(String id, {String by = ''}) => {'t': 'item', 'item': {'kind': 'stroke', 'id': id, 'by': by, 'color': '#1f2a44', 'width': 3, 'pts': [[0.1, 0.1], [0.5, 0.5]]}};
    final b = Board();
    expect(b.receive(stroke('a', by: student), tutor), isTrue);
    expect(b.items.single.by, tutor); // an item is always the sender's
    expect(b.receive(stroke('a'), tutor), isTrue);
    expect(b.items, hasLength(1)); // not added twice
    b.receive(stroke('b'), student);
    b.receive({'t': 'undo', 'id': 'a'}, student);
    expect(b.items, hasLength(2)); // not the student's
    b.receive({'t': 'undo', 'id': 'b'}, student);
    expect(b.items.map((x) => x.id), ['a']);
    expect(b.receive({'t': 'clear'}, student), isFalse);
    expect(b.items, hasLength(1));
    // Refused: a colour that isn't on the board, too many points, someone else sending the board.
    expect(b.receive({'t': 'item', 'item': {...stroke('c')['item'] as Map<String, dynamic>, 'color': '#123456'}}, student), isFalse);
    expect(b.receive({'t': 'item', 'item': {...stroke('c')['item'] as Map<String, dynamic>, 'pts': List.filled(700, [0, 0])}}, student), isFalse);
    expect(b.receive({'t': 'state', 'items': [], 'last': true}, 'guardian:u3'), isFalse);
    // A big board goes in parts that each fit in a data message, and fills in a newcomer's board.
    for (var i = 0; i < 300; i++) {
      b.receive({'t': 'item', 'item': {'kind': 'stroke', 'id': 's$i', 'color': '#16a34a', 'width': 3, 'pts': [for (var k = 0; k < 100; k++) [k / 100, 0.5]]}}, tutor);
    }
    final parts = b.stateParts();
    expect(parts.length, greaterThan(1));
    expect(parts.every((p) => jsonEncode(p).length < 15000), isTrue);
    expect(parts.last['last'], isTrue);
    final newcomer = Board();
    for (final p in parts) {
      newcomer.receive(jsonDecode(jsonEncode(p)) as Map<String, dynamic>, tutor);
    }
    expect(newcomer.items, hasLength(301));
    expect(b.receive({'t': 'clear'}, tutor), isTrue);
    expect(b.items, isEmpty);
    // Strokes are simplified and stay on the board.
    final s = simplifyStroke([for (var i = 0; i < 100; i++) [i / 1000, 0.2], [1.5, -0.2]]);
    expect(s.length, lessThan(40));
    expect(s.last, [1.0, 0.0]);
  });

  testWidgets('whiteboard: drawing sends a stroke; text is checked; only the tutor can clear', (tester) async {
    final sent = <Map<String, dynamic>>[];
    final board = Board();
    Widget view(bool tutor) => MaterialApp(home: Scaffold(body: SingleChildScrollView(child: SizedBox(width: 400, child: WhiteboardView(
        board: board, me: 'student:u2', isTutor: tutor, send: (m) { sent.add(m); board.receive(m, 'student:u2'); },
        blockText: (t) => t.contains('@') ? 'blocked' : null)))));
    await tester.pumpWidget(view(false));
    expect(find.text('Clear board'), findsNothing);
    await tester.drag(find.byKey(const Key('whiteboard-canvas')), const Offset(120, 60));
    await tester.pump();
    expect(sent.single['t'], 'item');
    final item = sent.single['item'] as Map<String, dynamic>;
    expect(item['kind'], 'stroke');
    expect((item['pts'] as List).every((p) => (p as List).every((n) => n >= 0 && n <= 1)), isTrue);
    await tester.tap(find.text('Text'));
    await tester.pump();
    await tester.enterText(find.byType(TextField), 'mail me a@b.co');
    await tester.tapAt(tester.getCenter(find.byKey(const Key('whiteboard-canvas'))));
    await tester.pump();
    expect(find.text('blocked'), findsOneWidget);
    expect(sent, hasLength(1));
    await tester.enterText(find.byType(TextField), 'x² + 2x');
    await tester.tapAt(tester.getCenter(find.byKey(const Key('whiteboard-canvas'))));
    await tester.pump();
    expect((sent.last['item'] as Map)['text'], 'x² + 2x');
    await tester.tap(find.text('Undo mine'));
    await tester.pump();
    expect(sent.last, {'t': 'undo', 'id': (sent[1]['item'] as Map)['id']});
    await tester.pumpWidget(view(true));
    expect(find.text('Clear board'), findsOneWidget);
  });

  testWidgets('Share screen in the app: on Android only, never for parents', (tester) async {
    final seen = <http.Request>[];
    callServers = 'main';
    lessonIn = const Duration(minutes: 5);
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    // A stand-in room: the connection is refused, so this checks the pre-join screen only.
    Future<Room> unreachable(String url, String token) async => throw Exception('unreachable');
    Widget app(Map<String, dynamic> b) => ChangeNotifierProvider.value(value: session, child: MaterialApp(supportedLocales: const [Locale('en'), Locale('am'), Locale('ar')],
        localizationsDelegates: GlobalMaterialLocalizations.delegates, home: LessonCallScreen(b: b, connect: unreachable)));
    await tester.pumpWidget(app(lesson()));
    await tester.pump();
    expect(find.text('Share screen'), findsNothing); // not in the room yet, and not Android here
    expect(LessonKeepAlive.isAndroid(), isFalse);
  });

  testWidgets('lesson reports: the tutor writes one; the lesson card shows it', (tester) async {
    final seen = <http.Request>[];
    asTutor = true;
    lessonIn = const Duration(hours: 5);
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(supportedLocales: const [Locale('en'), Locale('am'), Locale('ar')],
        localizationsDelegates: GlobalMaterialLocalizations.delegates, home: const TeachingScreen())));
    await tester.pump(const Duration(milliseconds: 500));
    await tester.scrollUntilVisible(find.text('Write a lesson report'), 200,
        scrollable: find.descendant(of: find.byType(TeachingLessons), matching: find.byType(Scrollable)).first);
    await tester.ensureVisible(find.text('Write a lesson report'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Write a lesson report'));
    await tester.pumpAndSettle();
    await tester.enterText(find.widgetWithText(TextField, 'What did you cover?'), 'Fractions');
    await tester.enterText(find.widgetWithText(TextField, 'Homework (optional)'), 'Page 42');
    await tester.tap(find.text('Doing well'));
    await tester.pump();
    await tester.tap(find.text('Save report'));
    await tester.pumpAndSettle();
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/bookings/P1/report').body), {'covered': 'Fractions', 'homework': 'Page 42', 'how_it_went': 'doing_well'});
    asTutor = false;
    lessonIn = const Duration(minutes: 5);
    // What the student or parent sees.
    await tester.pumpWidget(MaterialApp(home: Scaffold(body: LessonReportView(report: const {'covered': 'Fractions', 'homework': 'Page 42', 'how_it_went': 'excellent'}))));
    expect(find.text('Covered: Fractions'), findsOneWidget);
    expect(find.text('Homework: Page 42'), findsOneWidget);
    expect(find.text('Excellent'), findsOneWidget);
  });

  testWidgets('weekly lessons: the card says which week; the tutor accepts them all at once', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    final b = {...lesson(), 'id': 'S1', 'role': 'tutor', 'status': 'requested', 'series_id': 'X', 'series_index': 1, 'series_size': 3, 'series_waiting': 3};
    var changed = 0;
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: b, onChanged: () => changed++, extra: TutorLessonActions(b: b, onChanged: () => changed++)))))));
    expect(find.text('Weekly lesson 1 of 3'), findsOneWidget);
    expect(find.text('Accept'), findsOneWidget); // just this one is still possible
    await tester.tap(find.text('Accept all 3 weekly lessons'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));
    expect(seen.where((r) => r.url.path == '/api/v1/bookings/S1/accept-series'), hasLength(1));
    expect(find.textContaining('Accepted 2 lessons.'), findsOneWidget);
    expect(changed, 1);
    await tester.pump(const Duration(seconds: 5));
  });

  testWidgets('rating a lesson: stars and a comment; a parent rates a child lesson from Family', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    Widget card(Map<String, dynamic> b) => ChangeNotifierProvider.value(value: session,
        child: MaterialApp(home: Scaffold(body: SingleChildScrollView(child: LessonRating(b: b, onChanged: () {})))));
    await tester.pumpWidget(card({...lesson(), 'status': 'completed', 'can_review': true}));
    expect(find.text('Send review'), findsOneWidget);
    await tester.tap(find.byKey(const Key('star-4')));
    await tester.enterText(find.byType(TextField), 'Very clear');
    await tester.pump();
    await tester.tap(find.text('Send review'));
    await tester.pump();
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/bookings/B1/review').body), {'rating': 4, 'comment': 'Very clear'});
    await tester.pump(const Duration(seconds: 5));
    // A parent: the review goes through Family.
    await tester.pumpWidget(card({...lesson(), 'role': 'guardian', 'student_is_minor': true, 'status': 'completed', 'can_review': true}));
    expect(find.text('What went well? (optional, shown as “A parent”)'), findsOneWidget);
    await tester.tap(find.byKey(const Key('star-5')));
    await tester.pump();
    await tester.tap(find.text('Send review'));
    await tester.pump();
    expect(seen.where((r) => r.url.path == '/api/v1/family/bookings/B1/review'), hasLength(1));
    await tester.pump(const Duration(seconds: 5));
    // A child sees who can rate; a rated lesson shows the rating.
    await tester.pumpWidget(card({...lesson(), 'student_is_minor': true, 'status': 'completed'}));
    expect(find.text('Your parent or guardian can rate this lesson.'), findsOneWidget);
    await tester.pumpWidget(card({...lesson(), 'status': 'completed', 'my_review': {'rating': 3, 'comment': ''}}));
    expect(find.text('Your rating: ★★★'), findsOneWidget);
  });

  testWidgets("the parent's week lists tutor lessons with the tutor's report", (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: Scaffold(body: SingleChildScrollView(child: FamilyWeek())))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Tutor lessons'), findsOneWidget);
    expect(find.textContaining('Mathematics · Selam Ahmed'), findsOneWidget);
    expect(find.text('Covered: Fractions'), findsOneWidget);
    expect(find.text('Homework: Page 42'), findsOneWidget);
    expect(find.text('Doing well'), findsOneWidget);
    expect(find.text('You can rate this lesson in Family → your child → Tutor lessons.'), findsOneWidget);
  });


  test('phone screen sharing: Android always; iPhone only in builds with the extension', () {
    final android = LessonKeepAlive.isAndroid, iphone = PhoneScreenShare.isIPhone;
    addTearDown(() { LessonKeepAlive.isAndroid = android; PhoneScreenShare.isIPhone = iphone; });
    expect(PhoneScreenShare.builtForIPhone, isFalse); // normal builds and tests
    expect(PhoneScreenShare.available(), isFalse); // not a phone here
    LessonKeepAlive.isAndroid = () => true;
    expect(PhoneScreenShare.available(), isTrue);
    LessonKeepAlive.isAndroid = () => false;
    PhoneScreenShare.isIPhone = () => true;
    expect(PhoneScreenShare.available(), isTrue);
  });


  testWidgets('tutor list: filters ask the server and show the next free time', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: TutorsScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.lastWhere((r) => r.url.path == '/api/v1/tutors').url.queryParameters, {'sort': 'recommended'});
    expect(find.textContaining('Next free time'), findsNothing);
    await tester.ensureVisible(find.text('Free this week'));
    await tester.pump();
    await tester.tap(find.text('Free this week'));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.lastWhere((r) => r.url.path == '/api/v1/tutors').url.queryParameters, {'sort': 'recommended', 'free_week': 'true'});
    expect(find.textContaining('Next free time'), findsOneWidget);
    await tester.ensureVisible(find.text('4 stars or more'));
    await tester.pump();
    await tester.tap(find.text('4 stars or more'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.lastWhere((r) => r.url.path == '/api/v1/tutors').url.queryParameters['min_rating'], '4');
  });

  testWidgets('tutors answer a rating once, from Teaching → Ratings', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: Scaffold(body: TutorRatingsView()))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('★★★★  Sara'), findsOneWidget);
    expect(find.text('★★★★★  A parent'), findsOneWidget);
    expect(find.text('Your answer: Thank you!'), findsOneWidget);
    expect(find.text('Answer'), findsOneWidget); // only the one without an answer
    await tester.tap(find.text('Answer'));
    await tester.pumpAndSettle();
    await tester.enterText(find.byType(TextField), 'Thank you, see you next week.');
    await tester.pump();
    await tester.tap(find.text('Send answer'));
    await tester.pumpAndSettle();
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/tutors/me/reviews/V1/reply').body), {'text': 'Thank you, see you next week.'});
  });

  testWidgets('Book again: completed lessons offer it, and the same weekday and time is found', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'status': 'completed'}, onChanged: () {}))))));
    expect(find.text('Book again'), findsOneWidget);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'status': 'completed', 'role': 'guardian'}, onChanged: () {}))))));
    expect(find.text('Book again'), findsNothing); // parents don't book for their child
    final last = DateTime.now().add(const Duration(days: -7, hours: 2)).toUtc();
    final next = last.add(const Duration(days: 7)).toIso8601String();
    final other = last.add(const Duration(days: 8)).toIso8601String();
    expect(sameSlot([other, next], last.toIso8601String()), next);
    expect(sameSlot([other], last.toIso8601String()), isNull);
  });


  testWidgets('packages: Lessons lists them; unused lessons can be refunded', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: LessonsScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Lesson packages'), findsOneWidget);
    expect(find.textContaining('5 × Mathematics, 60 min'), findsOneWidget);
    expect(find.textContaining('3 of 5 left'), findsOneWidget);
    await tester.tap(find.text('Refund unused lessons'));
    await tester.pumpAndSettle();
    expect(find.textContaining("Refund the 3 lessons you haven't booked?"), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, 'Refund unused lessons'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.where((r) => r.url.path == '/api/v1/packages/K1/refund'), hasLength(1));
    await tester.pump(const Duration(seconds: 5));
    // Lesson cards say when a lesson comes from a package, and warn tutors about time off.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'package_id': 'K1', 'role': 'tutor', 'on_time_off': true}, onChanged: () {}))))));
    expect(find.text('From a lesson package'), findsOneWidget);
    expect(find.textContaining('day you marked as time off'), findsOneWidget);
  });

  testWidgets('tutors see and remove their time off; saved tutors filter', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: Scaffold(body: TimeOffView()))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Exams'), findsOneWidget);
    expect(find.text('1 waiting, 0 confirmed on these days'), findsOneWidget);
    await tester.tap(find.byTooltip('Remove time off'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.where((r) => r.method == 'DELETE' && r.url.path == '/api/v1/tutors/me/time-off/O1'), hasLength(1));
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: TutorsScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.tap(find.text('Saved tutors'));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.last.url.path, '/api/v1/tutors/favourites');
    expect(find.text('No saved tutors yet'), findsOneWidget);
  });


  testWidgets('group lessons: students see the seats and join one', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: Scaffold(body: GroupsList()))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Fractions together'), findsOneWidget);
    expect(find.text('2 of 4 seats left'), findsOneWidget);
    await tester.tap(find.byKey(const Key('join-G1')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.where((r) => r.method == 'POST' && r.url.path == '/api/v1/groups/G1/join'), hasLength(1));
    expect(find.text('You have a seat. See it in Lessons.'), findsOneWidget);
    await tester.pump(const Duration(seconds: 5));
    // A seat shows on its lesson card.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'group_id': 'G1', 'group_title': 'Fractions together', 'group_seats': 4, 'group_taken': 3}, onChanged: () {}))))));
    expect(find.text('Group lesson: Fractions together · 3 of 4 seats taken'), findsOneWidget);
  });

  testWidgets('tutors see who joined their group and can cancel it', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: Scaffold(body: MyGroupsView()))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Students: Sara'), findsOneWidget);
    expect(find.text('1 of 4 seats taken', findRichText: true), findsNothing);
    await tester.tap(find.text('Cancel group lesson'));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, 'Cancel group lesson'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.where((r) => r.url.path == '/api/v1/tutors/me/groups/G1/cancel'), hasLength(1));
    await tester.pump(const Duration(seconds: 5));
  });

  testWidgets('a discount code lowers the price before paying', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'can_pay': true, 'payment_status': 'awaiting_payment', 'price_amount': 400}, onChanged: () {}))))));
    expect(find.text('Pay 400 Birr'), findsOneWidget);
    await tester.tap(find.byKey(const Key('have-code')));
    await tester.pump();
    await tester.enterText(find.byKey(const Key('code-field')), 'NOPE');
    await tester.tap(find.text('Apply'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text("This discount code doesn't exist or isn't active."), findsOneWidget);
    await tester.pump(const Duration(seconds: 5));
    await tester.enterText(find.byKey(const Key('code-field')), 'WELCOME20');
    await tester.tap(find.text('Apply'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('WELCOME20: 20% off'), findsOneWidget);
    expect(find.text('Pay 320 Birr'), findsOneWidget);
    await tester.tap(find.byKey(const Key('pay')));
    await tester.pump(const Duration(milliseconds: 300));
    final co = seen.lastWhere((r) => r.url.path == '/api/v1/payments/bookings/B1/checkout');
    expect(jsonDecode(co.body), {'code': 'WELCOME20'});
    await tester.pump(const Duration(seconds: 5));
  });

  testWidgets('messages: list, read, send; calendar link', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: MessagesScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Selam Ahmed'), findsOneWidget);
    await tester.tap(find.text('You: Do you teach algebra?'));
    await tester.pumpAndSettle();
    expect(find.text('Yes, every evening.'), findsOneWidget);
    await tester.enterText(find.byKey(const Key('message-field')), 'Great, thank you!');
    await tester.tap(find.byKey(const Key('send-message')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Great, thank you!'), findsOneWidget);
    expect(jsonDecode(seen.lastWhere((r) => r.method == 'POST' && r.url.path == '/api/v1/messages/M1').body), {'body': 'Great, thank you!'});
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const Scaffold(body: CalendarLinkCard()))));
    await tester.tap(find.byKey(const Key('calendar-link')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Add to Google Calendar'), findsOneWidget);
    expect(seen.last.method, 'POST');
  });


  testWidgets('unread messages badge; lesson files open in the app', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(home: Scaffold(appBar: AppBar(actions: [MessagesIcon(onPressed: () {})])))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.byTooltip('Messages, 2 new'), findsOneWidget);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'files': [{'id': 'F1', 'name': 'Fractions.png', 'size_bytes': 2048, 'content_type': 'image/png', 'created_at': '2026-12-20T09:00:00Z',
                                                       'for_group': false, 'can_delete': false}]}, onChanged: () {}))))));
    expect(find.text('Lesson files'), findsOneWidget);
    expect(find.byKey(const Key('share-file')), findsNothing);  // students don't share files
    await tester.tap(find.text('Fractions.png'));
    await tester.pumpAndSettle();
    expect(seen.last.url.path, '/api/v1/lesson-files/F1');
    expect(find.byType(InteractiveViewer), findsOneWidget);
    // Tutors can share a photo of a worksheet on a confirmed lesson.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'role': 'tutor'}, onChanged: () {}))))));
    expect(find.byKey(const Key('share-file')), findsOneWidget);
  });

  testWidgets('tutors see and remove extra free times; invite friends', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: const MaterialApp(home: Scaffold(body: SingleChildScrollView(child: ExtraTimesSection())))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Extra free times'), findsOneWidget);
    expect(find.textContaining('1 booked'), findsOneWidget);
    await tester.tap(find.byTooltip('Remove extra time'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.where((r) => r.method == 'DELETE' && r.url.path == '/api/v1/tutors/me/extra-times/X1'), hasLength(1));
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const InviteFriendsScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Your code: K7M2Q9PX'), findsOneWidget);
    expect(find.text('THANKS-ABC234'), findsOneWidget);
    expect(find.text('3 friends joined · 1 had their first lesson'), findsOneWidget);
    tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(SystemChannels.platform, (call) async => null);
    await tester.tap(find.byKey(const Key('copy-invite')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Copied'), findsOneWidget);
    await tester.pump(const Duration(seconds: 5));
  });


  testWidgets('homework: the student hands it in, the tutor marks it', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: lesson(), onChanged: () {}))))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Fractions page 12'), findsOneWidget);
    expect(find.byKey(const Key('set-homework')), findsNothing);  // students don't set homework
    await tester.enterText(find.byKey(const Key('hw-answer-H1')), 'My answers');
    await tester.ensureVisible(find.byKey(const Key('hand-in-H1')));
    await tester.tap(find.byKey(const Key('hand-in-H1')));
    await tester.pump(const Duration(milliseconds: 300));
    final put = seen.lastWhere((r) => r.url.path == '/api/v1/homework/H1/submission');
    expect(put.method, 'PUT');
    expect(put.body, contains('My answers'));
    expect(find.textContaining('Handed in'), findsWidgets);
    await tester.pump(const Duration(seconds: 5));
    // The tutor sees the hand-in and marks it.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'id': 'R1', 'role': 'tutor'}, onChanged: () {}))))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('1 of 1 handed in'), findsOneWidget);
    expect(find.byKey(const Key('set-homework')), findsOneWidget);
    await tester.ensureVisible(find.byKey(const Key('mark-HS1')));
    await tester.tap(find.byKey(const Key('mark-HS1')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('hw-score')), '85');
    await tester.tap(find.widgetWithText(FilledButton, 'Mark'));
    await tester.pump(const Duration(milliseconds: 300));
    final mark = seen.lastWhere((r) => r.url.path == '/api/v1/homework/H1/submissions/HS1/mark');
    expect(jsonDecode(mark.body)['score'], 85);
    expect(find.textContaining('85 out of 100'), findsOneWidget);
  });

  testWidgets('moving a lesson and the tutor-did-not-come button', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    var changed = 0;
    final b = {...lesson(), 'free_cancel_until': DateTime.now().toUtc().add(const Duration(days: 2)).toIso8601String(), 'move': {'id': 'MV1', 'start_at': '2027-01-07T09:00:00Z', 'end_at': '2027-01-07T10:00:00Z', 'note': '', 'by_me': false, 'proposed_by': 'tutor'}};
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: b, onChanged: () => changed++))))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.textContaining('Free cancellation until'), findsOneWidget);
    expect(find.textContaining('Asked to move this lesson to'), findsOneWidget);
    await tester.ensureVisible(find.byKey(const Key('accept-move')));
    await tester.tap(find.byKey(const Key('accept-move')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.last.url.path, '/api/v1/bookings/B1/move/MV1/accept');
    expect(changed, 1);
    await tester.pump(const Duration(seconds: 5));
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'can_report_no_show': true}, onChanged: () => changed++))))));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.ensureVisible(find.text("The tutor didn't come"));
    await tester.tap(find.text("The tutor didn't come"));
    await tester.pumpAndSettle();
    await tester.tap(find.widgetWithText(FilledButton, "The tutor didn't come"));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.last.url.path, '/api/v1/bookings/B1/no-show');
    expect(changed, 2);
    await tester.pump(const Duration(seconds: 5));
  });

  testWidgets('study plan shows today and the week; earnings by month', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const StudyPlanScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Grade 8 national exam'), findsOneWidget);
    expect(find.text('34 days to go · 2027-02-01'), findsOneWidget);
    expect(find.text('Practice: Fractions'), findsOneWidget);
    expect(find.textContaining('Needs more practice'), findsOneWidget);
    expect(find.text('1/2'), findsOneWidget);
    await tester.tap(find.widgetWithText(FilledButton, 'Start'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.any((r) => r.method == 'POST' && r.url.path == '/api/v1/exams/chapters/CH2/practice'), isTrue);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: EarningsByMonth(money: (c) => birr(c / 100)))))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('2 lessons · 300 Birr more after upcoming lessons'), findsOneWidget);
    expect(find.text('600 Birr'), findsOneWidget);
  });


  testWidgets('gift pays a lesson; waiting list; tutor disputes a missed lesson', (tester) async {
    withGift = true;
    addTearDown(() => withGift = false);
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'payment_status': 'awaiting_payment', 'can_pay': true}, onChanged: () {}))))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Use my gift (500 Birr left)'), findsOneWidget);
    expect(find.text('Pay with my gift'), findsOneWidget);  // the gift covers the 400 Birr lesson
    await tester.tap(find.byKey(const Key('pay')));
    await tester.pump(const Duration(milliseconds: 300));
    final co = seen.lastWhere((r) => r.url.path == '/api/v1/payments/bookings/B1/checkout');
    expect(jsonDecode(co.body)['gift_code'], 'GIFT-ABCDEFGHJK');
    await tester.pump(const Duration(seconds: 5));
    // A full group: join the waiting list.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: GroupTile(g: {...groupLesson(), 'seats_left': 0, 'waiting': 0, 'my_waitlist_place': null}))))));
    await tester.tap(find.byKey(const Key('wait-G1')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(seen.last.method, 'POST');
    expect(find.text('You are number 1 on the waiting list.'), findsOneWidget);
    // The tutor disputes a lesson the student marked as missed.
    var changed = 0;
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'id': 'R1', 'role': 'tutor', 'status': 'cancelled', 'payment_status': 'refund_pending',
                               'dispute': {'status': 'can_dispute', 'until': '2027-01-02T10:00:00Z'}}, onChanged: () => changed++))))));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.ensureVisible(find.byKey(const Key('dispute')));
    await tester.tap(find.byKey(const Key('dispute')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('dispute-note')), 'I waited in the room for 30 minutes.');
    await tester.tap(find.widgetWithText(FilledButton, 'I did come: dispute'));
    await tester.pump(const Duration(milliseconds: 300));
    expect(jsonDecode(seen.last.body)['note'], 'I waited in the room for 30 minutes.');
    expect(changed, 1);
    await tester.pump(const Duration(seconds: 5));
    // Gifts screen.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const GiftsScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Your gift money: 500 Birr'), findsOneWidget);
  });

  testWidgets('tutor badges and promotion; private lesson note; certificates', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const TutorsScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('New students: 20% off the first lesson'), findsOneWidget);
    expect(find.text('Qualification checked'), findsOneWidget);  // the list shows the badge; the detail page adds what it is
    expect(find.text('ID checked'), findsNothing);  // every tutor has it, so the list doesn't repeat it
    // A private note on a lesson.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'my_note': null, 'promo': 'first_discount'}, onChanged: () {}))))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('First-lesson discount for new students'), findsOneWidget);
    await tester.ensureVisible(find.byKey(const Key('note-B1')));
    await tester.tap(find.byKey(const Key('note-B1')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('lesson-note')), 'Ask about common denominators.');
    await tester.tap(find.widgetWithText(FilledButton, 'Save note'));
    await tester.pump(const Duration(milliseconds: 300));
    final put = seen.lastWhere((r) => r.url.path == '/api/v1/bookings/B1/my-note');
    expect(put.method, 'PUT');
    expect(find.text('My note: Ask about common denominators.'), findsOneWidget);
    await tester.pump(const Duration(seconds: 5));
    // The tutor's card has no note.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: Scaffold(body: SingleChildScrollView(
        child: BookingCard(b: {...lesson(), 'role': 'tutor', 'my_note': null}, onChanged: () {}))))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.byKey(const Key('note-B1')), findsNothing);
    // Certificates.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const CertificatesScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('30-day learning streak'), findsOneWidget);
    expect(find.textContaining('ABCD-EFGH-JKLM'), findsOneWidget);
  });

  testWidgets('word review: show, grade, add; data saver; monthly report', (tester) async {
    final seen = <http.Request>[];
    reviewQueue = [reviewCard('R1', 'ቤት')];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const WordReviewScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('ቤት'), findsOneWidget);
    await tester.tap(find.byKey(const Key('show-answer')));
    await tester.pump();
    expect(find.text('house'), findsOneWidget);
    await tester.tap(find.byKey(const Key('grade-good')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/reviews/cards/R1/grade').body), {'grade': 'good'});
    expect(find.text('Well done! You reviewed 1 words.'), findsOneWidget);
    // My words: the list and adding one.
    await tester.tap(find.text('My words'));
    await tester.pumpAndSettle();
    expect(find.text('harvest'), findsOneWidget);
    await tester.tap(find.byKey(const Key('add-word')));
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('word-front')), 'kitab');
    await tester.enterText(find.byKey(const Key('word-back')), 'book');
    await tester.tap(find.widgetWithText(FilledButton, 'Save word'));
    await tester.pump(const Duration(milliseconds: 300));
    final added = jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/reviews/cards' && r.method == 'POST').body);
    expect(added, {'source': 'own', 'language': 'en', 'front': 'kitab', 'back': 'book', 'example': ''});
    await tester.pump(const Duration(seconds: 5));
    // Data saver.
    expect(session.dataSaver, false);
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const DataSaverScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.tap(find.byKey(const Key('data-saver')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/me/profile').body), {'data_saver': true});
    expect(session.dataSaver, true);
    // A monthly report from the tutor.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const Scaffold(body: SingleChildScrollView(child: MonthlyReportsList())))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Reads short stories with confidence.'), findsOneWidget);
    expect(find.textContaining('Hana T'), findsOneWidget);
  });

  testWidgets('weekly goal and streak freeze; easier reading; class board', (tester) async {
    final seen = <http.Request>[];
    goalNow = emptyGoal();
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const Scaffold(body: SingleChildScrollView(child: WeeklyGoalCard())))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('Set a small goal for each week. It helps you keep going.'), findsOneWidget);
    await tester.tap(find.byKey(const Key('goal-edit')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const Key('goal-kind-exercises')));
    await tester.pump();
    await tester.enterText(find.byKey(const Key('goal-target')), '12');
    await tester.tap(find.byKey(const Key('goal-save')));
    await tester.pumpAndSettle();
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/goals/me' && r.method == 'PUT').body), {'kind': 'exercises', 'target': 12});
    expect(find.text('1 of 12 exercises this week'), findsOneWidget);
    await tester.tap(find.byKey(const Key('use-freeze')));
    await tester.pumpAndSettle();
    expect(seen.any((r) => r.url.path == '/api/v1/goals/freeze' && r.method == 'POST'), true);
    expect(find.text('You used this month’s streak freeze. You get a new one next month.'), findsOneWidget);
    await tester.pump(const Duration(seconds: 5));
    // Easier to see and read.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const EasyReadingScreen())));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.tap(find.byKey(const Key('pref-high_contrast')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/me/profile').body), {'high_contrast': true});
    expect(session.highContrast, true);
    expect(lisanTheme(highContrast: true).scaffoldBackgroundColor, Colors.white);
    // The class board: first names and points, my row marked.
    await tester.pumpWidget(ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: const Scaffold(body: SingleChildScrollView(child: ClassBoardView(classId: 'K1'))))));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('1. Sara (you)'), findsOneWidget);
    expect(find.text('10 points'), findsOneWidget);
  });

  testWidgets('placement test; offline practice; quiz duel; class notes', (tester) async {
    final seen = <http.Request>[];
    final session = Session(Api(client: fakeBackend(seen)));
    await session.login('sara@example.com', 'right-password');
    Widget app(Widget home) => ChangeNotifierProvider.value(value: session, child: MaterialApp(key: UniqueKey(), home: home));
    // Placement.
    await tester.pumpWidget(app(const PlacementScreen()));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.tap(find.byKey(const Key('placement-start')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('1. Seven is prime.'), findsOneWidget);
    await tester.tap(find.byKey(const Key('q-PQ1-true')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('placement-next')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/placement/P1/answer').body), {'value': true, 'question_id': 'PQ1'});
    expect(find.text('Start Mathematics at Grade 7'), findsOneWidget);
    // Offline practice: save, answer, send.
    await tester.pumpWidget(app(const Scaffold(body: SaveOfflinePractice(chapterId: 'CH1'))));
    await tester.runAsync(() async {
      await tester.tap(find.byKey(const Key('save-practice-offline')));
      await Future<void>.delayed(const Duration(milliseconds: 200));
    });
    await tester.pump(const Duration(seconds: 5));
    final packs = await tester.runAsync(() => OfflineStore.instance.pinned());
    expect(packs!.single.key, '${practicePackPrefix}AT9');
    await tester.pumpWidget(app(OfflinePackScreen(storeKey: packs.single.key)));
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 100)));
    await tester.pump();
    await tester.runAsync(() async {
      await tester.tap(find.byKey(const Key('q-OQ1-true')));
      await Future<void>.delayed(const Duration(milliseconds: 100));
    });
    await tester.pump();
    await tester.runAsync(() async {
      await tester.tap(find.byKey(const Key('pack-send')));
      await Future<void>.delayed(const Duration(milliseconds: 200));
    });
    await tester.pump(const Duration(milliseconds: 300));
    expect(jsonDecode(seen.lastWhere((r) => r.url.path == '/api/v1/exams/attempts/AT9/offline-submit').body), {'answers': [{'value': true, 'question_id': 'OQ1'}]});
    expect(await tester.runAsync(() => OfflineStore.instance.pinned()), isEmpty);
    await tester.pump(const Duration(seconds: 5));
    // Quiz duel.
    await tester.pumpWidget(app(const DuelPlayScreen(id: 'D1')));
    await tester.pump(const Duration(milliseconds: 300));
    await tester.tap(find.byKey(const Key('q-DQ1-true')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('duel-finish')));
    await tester.pump(const Duration(milliseconds: 300));
    expect(find.text('You won! You 1 – 0 Abel'), findsOneWidget);
    // Class notes.
    await tester.runAsync(() => initializeDateFormatting('en'));
    await tester.pumpWidget(app(const Scaffold(body: ClassNotesView(notes: [{'id': 'N1', 'text': 'Bring your ruler.', 'author': 'Selam', 'created_at': '2026-12-29T10:00:00Z'}]))));
    expect(find.text('Bring your ruler.'), findsOneWidget);
  });

}

class FakePush implements PushClient {
  bool allow = true;
  bool deleted = false;
  final openedCtl = StreamController<void>.broadcast();
  final foregroundCtl = StreamController<String>.broadcast();
  @override
  bool get configured => true;
  @override
  String get platform => 'android';
  @override
  Future<String?> requestToken() async => allow ? 'phone-token-123456789012' : null;
  @override
  Future<void> deleteToken() async => deleted = true;
  @override
  Stream<String> get tokenRefresh => const Stream.empty();
  @override
  Stream<void> get opened => openedCtl.stream;
  @override
  Stream<String> get foreground => foregroundCtl.stream;
}
