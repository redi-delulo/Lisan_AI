import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../language.dart';
import '../session.dart';
import '../ui.dart';

class WelcomeScreen extends StatelessWidget {
  const WelcomeScreen({super.key});
  @override
  Widget build(BuildContext context) => Scaffold(
        body: SafeArea(
          child: ListView(padding: const EdgeInsets.all(24), children: [
            const Align(alignment: AlignmentDirectional.centerEnd, child: LanguageButton()),
            const SizedBox(height: 4),
            Center(child: Image.asset('assets/logo.png', height: 96)),
            const SizedBox(height: 20),
            const Center(child: H('Lisan AI Tutor', size: 28)),
            const SizedBox(height: 6),
            Center(child: Text('English | العربية | አማርኛ | ስልጥኘ', style: TextStyle(color: Brand.green, fontWeight: FontWeight.w700))),
            const SizedBox(height: 14),
            Text(tr('Practise languages with an AI tutor, study Ethiopian school subjects, prepare for exams and learn with verified tutors.'),
                textAlign: TextAlign.center, style: TextStyle(fontSize: 16, color: Brand.textSecondary, fontWeight: FontWeight.w600)),
            const SizedBox(height: 32),
            FilledButton(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SignInScreen())), child: Text(tr('Sign in'))),
            const SizedBox(height: 12),
            OutlinedButton(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SignUpScreen())), child: Text(tr('Create an account'))),
            const SizedBox(height: 16),
            const Muted('Children under 13 get an account from a parent: the parent creates it in Family.', size: 13),
          ]),
        ),
      );
}

class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key});
  @override
  State<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends State<SignInScreen> {
  final _login = TextEditingController();
  final _password = TextEditingController();
  String? _error;
  bool _busy = false;

  Future<void> _submit() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await context.read<Session>().login(_login.text.trim(), _password.text);
      if (mounted) Navigator.of(context).popUntil((r) => r.isFirst);
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(tr('Sign in'))),
        body: ListView(padding: const EdgeInsets.all(20), children: [
          TextField(key: const Key('login'), controller: _login, keyboardType: TextInputType.emailAddress, autofillHints: const [AutofillHints.email, AutofillHints.username],
              decoration: InputDecoration(labelText: tr('Email or username'))),
          const SizedBox(height: 12),
          TextField(key: const Key('password'), controller: _password, obscureText: true, autofillHints: const [AutofillHints.password],
              decoration: InputDecoration(labelText: tr('Password')), onSubmitted: (_) => _submit()),
          const SizedBox(height: 16),
          if (_error != null) ...[ErrorBox(_error!), const SizedBox(height: 12)],
          FilledButton(onPressed: _busy ? null : _submit, child: _busy ? const SizedBox(height: 20, width: 20, child: CircularProgressIndicator(strokeWidth: 2)) : Text(tr('Sign in'))),
          const SizedBox(height: 12),
          const Muted('Forgot your password? Reset it on the Lisan website.', size: 13),
        ]),
      );
}

class SignUpScreen extends StatefulWidget {
  const SignUpScreen({super.key});
  @override
  State<SignUpScreen> createState() => _SignUpScreenState();
}

class _SignUpScreenState extends State<SignUpScreen> {
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _guardian = TextEditingController();
  String _role = 'student';
  DateTime? _dob;
  String? _error;
  bool _busy = false;

  int? get _age {
    if (_dob == null) return null;
    final n = DateTime.now();
    return n.year - _dob!.year - ((n.month < _dob!.month || (n.month == _dob!.month && n.day < _dob!.day)) ? 1 : 0);
  }

  Future<void> _submit() async {
    final age = _age;
    if (age == null) return setState(() => _error = tr('Choose your date of birth.'));
    if (_role == 'student' && age < 13) return setState(() => _error = tr('Children under 13 need a parent to create their account in Family.'));
    if (_role == 'parent' && age < 18) return setState(() => _error = tr('Parents and guardians must be 18 or older.'));
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await context.read<Session>().signup({
        'full_name': _name.text.trim(), 'email': _email.text.trim(), 'password': _password.text, 'role': _role,
        'date_of_birth': '${_dob!.year.toString().padLeft(4, '0')}-${_dob!.month.toString().padLeft(2, '0')}-${_dob!.day.toString().padLeft(2, '0')}',
        if (_role == 'student' && age < 18) 'guardian_email': _guardian.text.trim(),
        'time_zone': DateTime.now().timeZoneName == 'EAT' ? 'Africa/Addis_Ababa' : 'UTC',
      });
      if (mounted) Navigator.of(context).popUntil((r) => r.isFirst);
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final minor = _role == 'student' && (_age ?? 99) < 18 && (_age ?? 0) >= 13;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Create an account'))),
      body: ListView(padding: EdgeInsets.all(20), children: [
        SegmentedButton<String>(
          segments: [ButtonSegment(value: 'student', label: Text(tr('Student'))), ButtonSegment(value: 'parent', label: Text(tr('Parent / Guardian')))],
          selected: {_role},
          onSelectionChanged: (v) => setState(() => _role = v.first),
        ),
        const SizedBox(height: 12),
        TextField(controller: _name, decoration: InputDecoration(labelText: tr('Full name'))),
        const SizedBox(height: 12),
        TextField(controller: _email, keyboardType: TextInputType.emailAddress, decoration: InputDecoration(labelText: tr('Email'))),
        const SizedBox(height: 12),
        TextField(controller: _password, obscureText: true, decoration: InputDecoration(labelText: tr('Password (at least 10 characters)'))),
        const SizedBox(height: 12),
        OutlinedButton.icon(
          icon: const Icon(Icons.cake_outlined),
          label: Text(_dob == null ? tr('Date of birth') : '${_dob!.day}/${_dob!.month}/${_dob!.year}'),
          onPressed: () async {
            final d = await showDatePicker(context: context, firstDate: DateTime(1920), lastDate: DateTime.now(), initialDate: DateTime(2008));
            if (d != null) setState(() => _dob = d);
          },
        ),
        if (minor) ...[
          const SizedBox(height: 12),
          TextField(controller: _guardian, keyboardType: TextInputType.emailAddress, decoration: const InputDecoration(labelText: "Parent or guardian's email")),
          const SizedBox(height: 6),
          const Muted('Because you are under 18, we ask your parent or guardian to agree first.', size: 13),
        ],
        const SizedBox(height: 16),
        if (_error != null) ...[ErrorBox(_error!), const SizedBox(height: 12)],
        FilledButton(onPressed: _busy ? null : _submit, child: Text(tr('Create account'))),
        const SizedBox(height: 12),
        const Muted('We will email you a link to verify your address.', size: 13),
      ]),
    );
  }
}
