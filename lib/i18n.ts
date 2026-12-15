/**
 * Interface translations. English text is the key; a missing translation falls back to English, so a screen
 * that is not translated yet still works. Amharic and Arabic were written for Lisan and must be checked by
 * native speakers before launch (see docs/TRANSLATIONS.md). Arabic pages are laid out right-to-left.
 */
import { am2, ar2 } from "./i18n-stage2"
import { am3, ar3 } from "./i18n-stage3"
import { am4, ar4 } from "./i18n-stage4"
import { am5, ar5 } from "./i18n-stage5"
import { am6, ar6 } from "./i18n-stage6"
import { am7, ar7 } from "./i18n-stage7"

export type Locale = "en" | "am" | "ar"
export const LOCALES: Array<[Locale, string]> = [["en", "English"], ["am", "አማርኛ"], ["ar", "العربية"]]
export const LOCALE_COOKIE = "lisan_lang"
export const isLocale = (v: unknown): v is Locale => v === "en" || v === "am" || v === "ar"
export const dirOf = (l: Locale) => (l === "ar" ? "rtl" : "ltr")

type Dict = Record<string, string>

const am: Dict = {
  // Navigation and shared states
  "Home": "መነሻ", "Learn": "ተማር", "AI Tutor": "AI አስተማሪ", "Ethio School": "ኢትዮ ትምህርት ቤት", "Find Tutors": "አስጠኚ ፈልግ",
  "Pricing": "ዋጋ", "About": "ስለ እኛ", "School": "ትምህርት ቤት", "Chat": "ውይይት", "Profile": "መገለጫ",
  "Login": "ግባ", "Sign Up": "ተመዝገብ", "Student Help Center": "የተማሪ እገዛ ማዕከል", "Help": "እገዛ", "Open profile": "መገለጫ ክፈት",
  "Loading...": "በመጫን ላይ...", "Loading…": "በመጫን ላይ…", "Try again": "እንደገና ሞክር", "Coming soon": "በቅርቡ", "Go back": "ተመለስ",
  "Please sign in": "እባክዎ ይግቡ", "Sign in or create a free account to continue.": "ለመቀጠል ይግቡ ወይም ነፃ መለያ ይፍጠሩ።",
  "Sign In": "ግባ", "Sign in": "ግባ", "Create Account": "መለያ ፍጠር", "Create account": "መለያ ፍጠር", "Cannot reach the server right now.": "አሁን ከአገልጋዩ ጋር መገናኘት አልተቻለም።",
  "Language": "ቋንቋ", "Main navigation": "ዋና ማውጫ", "Mobile navigation": "የስልክ ማውጫ",
  "Student": "ተማሪ", "Parent": "ወላጅ", "Teacher": "አስተማሪ", "Admin": "አስተዳዳሪ", "Super Admin": "ዋና አስተዳዳሪ", "Finance": "ፋይናንስ",
  "Support": "ድጋፍ", "Reviewer": "ገምጋሚ", "Contributor": "አበርካች", "Member": "አባል",
  "Something went wrong. Please try again.": "የሆነ ችግር ተፈጥሯል። እባክዎ እንደገና ይሞክሩ።",
  // Welcome and slogans
  "Learn Smarter.": "በብልሃት ተማር።", "Practice More.": "የበለጠ ተለማመድ።", "Achieve More.": "የበለጠ አሳካ።",
  "Learn Smarter. Practice More. Achieve More.": "በብልሃት ተማር። የበለጠ ተለማመድ። የበለጠ አሳካ።",
  "AI practice for English, Arabic and Amharic, plus Ethiopian school learning for Grades 1–12.": "ለእንግሊዝኛ፣ ለዐረብኛ እና ለአማርኛ የAI ልምምድ፣ እንዲሁም ከ1ኛ–12ኛ ክፍል የኢትዮጵያ ትምህርት።",
  "Practise anytime": "በማንኛውም ጊዜ ይለማመዱ", "Grades 1–12": "ከ1ኛ–12ኛ ክፍል", "Amharic help": "የአማርኛ እገዛ", "Explanations in Amharic": "ማብራሪያ በአማርኛ",
  "Continue learning": "መማር ቀጥል", "Get Started": "ጀምር", "No ads.": "ማስታወቂያ የለም።", "Read the Student Help Center": "የተማሪ እገዛ ማዕከልን ያንብቡ",
  // Home
  "Welcome back,": "እንኳን ደህና ተመለሱ፣", "Learn Languages. Excel in School.": "ቋንቋ ይማሩ። በትምህርት ቤት ይብለጡ።", "Achieve More with AI.": "በAI የበለጠ ያሳኩ።",
  "AI tutoring for English, Arabic and Amharic, with Ethiopian school subjects (Grades 1–12), human tutors and exam practice.":
    "ለእንግሊዝኛ፣ ለዐረብኛ እና ለአማርኛ የAI ትምህርት እገዛ፣ ከኢትዮጵያ የትምህርት ዓይነቶች (ከ1ኛ–12ኛ ክፍል)፣ ከሰው አስጠኚዎች እና ከፈተና ልምምድ ጋር።",
  "Start AI Tutor": "AI አስተማሪ ጀምር", "Start Learning Free": "በነፃ መማር ጀምር", "How it works": "እንዴት ይሰራል",
  "Learn a Language": "ቋንቋ ተማር", "See all": "ሁሉንም እይ",
  "English": "እንግሊዝኛ", "Arabic": "ዐረብኛ", "Amharic": "አማርኛ", "Siltigna": "ስልጥኛ",
  "Speaking, grammar, reading & writing": "መናገር፣ ሰዋሰው፣ ማንበብ እና መጻፍ", "Read, write & speak": "ማንበብ፣ መጻፍ እና መናገር",
  "Words & proverbs checked by native speakers": "በአፍ መፍቻ ተናጋሪዎች የተረጋገጡ ቃላትና ምሳሌዎች",
  "Ethiopian School Learning": "የኢትዮጵያ ትምህርት ቤት ትምህርት", "Study by grade, subject and textbook.": "በክፍል፣ በትምህርት ዓይነት እና በመማሪያ መጽሐፍ ይማሩ።",
  "Grade {n}": "{n}ኛ ክፍል", "Popular Subjects": "ተወዳጅ የትምህርት ዓይነቶች",
  "Mathematics": "ሒሳብ", "Science": "ሳይንስ", "Biology": "ባዮሎጂ", "Geography": "ጂኦግራፊ", "Civics": "ዜግነት", "ICT": "አይሲቲ",
  "My Family": "ቤተሰቤ", "Add children, set learning limits and see their practice.": "ልጆችን ያክሉ፣ የመማሪያ ገደቦችን ያስቀምጡ እና ልምምዳቸውን ይመልከቱ።",
  "New here? Read the Student Help Center": "አዲስ ነዎት? የተማሪ እገዛ ማዕከልን ያንብቡ",
  "How to use the AI tutor, learn well and stay safe online.": "AI አስተማሪውን እንዴት እንደሚጠቀሙ፣ በደንብ እንደሚማሩ እና በኢንተርኔት ደህንነትዎን እንደሚጠብቁ።",
  "Exam Preparation": "የፈተና ዝግጅት", "Practice tests, mock exams and feedback.": "የልምምድ ፈተናዎች፣ ሞዴል ፈተናዎች እና ግብረ መልስ።",
  "Competitions": "ውድድሮች", "Math, science, English and coding challenges.": "የሒሳብ፣ የሳይንስ፣ የእንግሊዝኛ እና የኮዲንግ ውድድሮች።",
  "Parent Control": "የወላጅ ቁጥጥር", "Add children, set limits and see their AI practice.": "ልጆችን ያክሉ፣ ገደብ ያስቀምጡ እና የAI ልምምዳቸውን ይመልከቱ።",
  "Textbooks & Practice": "መማሪያ መጻሕፍት እና ልምምድ", "Licensed curriculum books with AI help, chapter by chapter.": "ፈቃድ ያላቸው የሥርዓተ ትምህርት መጻሕፍት ከAI እገዛ ጋር፣ ምዕራፍ በምዕራፍ።",
  "Progress & Reports": "እድገት እና ሪፖርቶች", "Track learning, results and improvement.": "ትምህርትን፣ ውጤትን እና መሻሻልን ይከታተሉ።",
  "AI Tutor — Practice Now": "AI አስተማሪ — አሁን ይለማመዱ", "Chat, get grammar feedback and learn at your own pace.": "ይወያዩ፣ የሰዋሰው ግብረ መልስ ያግኙ እና በራስዎ ፍጥነት ይማሩ።",
  "Human Tutors": "የሰው አስጠኚዎች", "Verified tutors": "የተረጋገጡ አስጠኚዎች", "Flexible scheduling": "ተለዋዋጭ የጊዜ ሰሌዳ",
  "Parent approval for children": "ለልጆች የወላጅ ፈቃድ", "Find a tutor": "አስጠኚ ፈልግ",
  "My Learning Progress": "የትምህርት እድገቴ", "Sign in to save your practice and follow your progress.": "ልምምድዎን ለማስቀመጥ እና እድገትዎን ለመከታተል ይግቡ።",
  "{earned} of {total} badges · See my progress": "ከ{total} ባጆች {earned} · እድገቴን እይ",
  "Learn today to start a streak.": "ተከታታይነት ለመጀመር ዛሬ ይማሩ።", "{n}-day streak.": "{n} ተከታታይ ቀናት።",
  "You learned today.": "ዛሬ ተምረዋል።", "Learn today to keep it going.": "እንዲቀጥል ዛሬ ይማሩ።",
  // Learn
  "Choose how you want to practise today.": "ዛሬ እንዴት መለማመድ እንደሚፈልጉ ይምረጡ።",
  "Conversation practice": "የውይይት ልምምድ", "Chat with the AI tutor in English, Arabic or Amharic.": "ከAI አስተማሪው ጋር በእንግሊዝኛ፣ በዐረብኛ ወይም በአማርኛ ይወያዩ።",
  "Grammar feedback": "የሰዋሰው ግብረ መልስ", "Get corrections, simple explanations and tips.": "እርማቶችን፣ ቀላል ማብራሪያዎችን እና ምክሮችን ያግኙ።",
  "Vocabulary builder": "የቃላት ማዳበሪያ", "5 new words with meanings, examples and read-aloud.": "5 አዳዲስ ቃላት ከትርጉም፣ ከምሳሌ እና ከድምፅ ንባብ ጋር።", "Practise words": "ቃላትን ተለማመድ",
  "Grammar quiz": "የሰዋሰው ጥያቄ", "One question at a time, checked straight away.": "አንድ ጥያቄ በአንድ ጊዜ፣ ወዲያውኑ ይታረማል።", "Start quiz": "ጥያቄውን ጀምር",
  "Speaking practice": "የንግግር ልምምድ",
  "Talk to the AI tutor with your microphone instead of typing. (Pronunciation scoring is not available yet.)": "ከመጻፍ ይልቅ በማይክሮፎንዎ ከAI አስተማሪው ጋር ይነጋገሩ። (የአነባበብ ውጤት መስጠት ገና አልተዘጋጀም።)",
  "Start speaking": "መናገር ጀምር", "Listening lab": "የማዳመጥ ልምምድ", "Your device reads a short story aloud; answer 3 questions.": "መሣሪያዎ አጭር ታሪክ ጮክ ብሎ ያነባል፤ 3 ጥያቄዎችን ይመልሱ።",
  "Start listening": "ማዳመጥ ጀምር", "Maths, science, English and coding challenges. One try, ranked results.": "የሒሳብ፣ የሳይንስ፣ የእንግሊዝኛ እና የኮዲንግ ውድድሮች። አንድ ሙከራ፣ በደረጃ የተቀመጠ ውጤት።",
  "See competitions": "ውድድሮችን እይ", "Siltigna words & proverbs": "የስልጥኛ ቃላትና ምሳሌዎች",
  "Checked words, proverbs and a quiz. Native speakers can suggest words.": "የተረጋገጡ ቃላት፣ ምሳሌዎች እና ጥያቄ። የአፍ መፍቻ ተናጋሪዎች ቃላትን መጠቆም ይችላሉ።",
  "Open Siltigna": "ስልጥኛን ክፈት", "Start with AI Tutor": "በAI አስተማሪ ጀምር", "Not available yet": "ገና አልተዘጋጀም",
  // Sign in / sign up / password
  "Email or username": "ኢሜይል ወይም የተጠቃሚ ስም", "Children whose parent made their account use their username.": "ወላጃቸው መለያ የከፈተላቸው ልጆች የተጠቃሚ ስማቸውን ይጠቀማሉ።",
  "Password": "የይለፍ ቃል", "Your password": "የይለፍ ቃልዎ", "Forgot password?": "የይለፍ ቃል ረሱ?", "No account yet?": "መለያ የለዎትም?",
  "Free to start. No card needed.": "በነፃ ይጀምሩ። ካርድ አያስፈልግም።", "Full name": "ሙሉ ስም", "Your full name": "ሙሉ ስምዎ", "Email address": "የኢሜይል አድራሻ",
  "At least 10 characters": "ቢያንስ 10 ቁምፊዎች", "Use 10+ characters with letters and numbers.": "ፊደላትና ቁጥሮች ያሉት 10 ወይም ከዚያ በላይ ቁምፊ ይጠቀሙ።",
  "I am a": "እኔ", "Parent / Guardian": "ወላጅ / አሳዳጊ", "Date of birth": "የትውልድ ቀን", "We use this to keep younger students safe.": "ይህን ትናንሽ ተማሪዎችን ለመጠበቅ እንጠቀምበታለን።",
  "Students under 13 need a parent to create their account. Ask your parent to sign up as a Parent and add you from their Family page.":
    "ከ13 ዓመት በታች ያሉ ተማሪዎችን መለያ ወላጅ መፍጠር አለበት። ወላጅዎ እንደ ወላጅ ተመዝግበው ከቤተሰብ ገጻቸው እንዲያክሉዎት ይጠይቁ።",
  "Parent accounts are for adults (18 or older).": "የወላጅ መለያዎች ለአዋቂዎች (18 ዓመትና ከዚያ በላይ) ናቸው።",
  "Parent or guardian's email": "የወላጅ ወይም የአሳዳጊ ኢሜይል",
  "We will ask them to approve your account. You can use the AI tutor after they approve.": "መለያዎን እንዲያጸድቁ እንጠይቃቸዋለን። ካጸደቁ በኋላ AI አስተማሪውን መጠቀም ይችላሉ።",
  "Grade (optional)": "ክፍል (አማራጭ)", "Not in school / prefer not to say": "ትምህርት ቤት አልገባሁም / መናገር አልፈልግም",
  "I speak": "የምናገረው", "I want to learn": "መማር የምፈልገው",
  "Want to teach on Lisan? Create an account, then apply on the Teach page.": "በሊሳን ላይ ማስተማር ይፈልጋሉ? መለያ ይፍጠሩ፣ ከዚያ በማስተማሪያ ገጹ ላይ ያመልክቱ።",
  "By creating an account you agree to our terms of use and privacy policy.": "መለያ በመፍጠር የአጠቃቀም ደንቦቻችንን እና የግላዊነት መመሪያችንን ይቀበላሉ።",
  "Terms of use": "የአጠቃቀም ደንቦች", "Privacy policy": "የግላዊነት መመሪያ", "Already have an account?": "መለያ አለዎት?",
  "Verify your email": "ኢሜይልዎን ያረጋግጡ", "This keeps your account safe.": "ይህ መለያዎን ይጠብቃል።",
  "Your email is verified. You can now use the AI tutor.": "ኢሜይልዎ ተረጋግጧል። አሁን AI አስተማሪውን መጠቀም ይችላሉ።", "Your email is already verified.": "ኢሜይልዎ አስቀድሞ ተረጋግጧል።",
  "Send a new link": "አዲስ ሊንክ ላክ", "We sent a new link. Please check your email.": "አዲስ ሊንክ ልከናል። እባክዎ ኢሜይልዎን ይመልከቱ።", "Continue": "ቀጥል",
  "Forgot Password": "የይለፍ ቃል ረሳሁ", "We will email you a reset link.": "የይለፍ ቃል መቀየሪያ ሊንክ በኢሜይል እንልክልዎታለን።",
  "Send reset link": "የመቀየሪያ ሊንክ ላክ", "Back to sign in": "ወደ መግቢያ ተመለስ",
}

const ar: Dict = {
  "Home": "الرئيسية", "Learn": "تعلّم", "AI Tutor": "المعلم الذكي", "Ethio School": "المدرسة الإثيوبية", "Find Tutors": "ابحث عن مدرس",
  "Pricing": "الأسعار", "About": "من نحن", "School": "المدرسة", "Chat": "محادثة", "Profile": "حسابي",
  "Login": "دخول", "Sign Up": "إنشاء حساب", "Student Help Center": "مركز مساعدة الطلاب", "Help": "مساعدة", "Open profile": "فتح الملف الشخصي",
  "Loading...": "جارٍ التحميل...", "Loading…": "جارٍ التحميل…", "Try again": "حاول مرة أخرى", "Coming soon": "قريبًا", "Go back": "رجوع",
  "Please sign in": "يرجى تسجيل الدخول", "Sign in or create a free account to continue.": "سجّل الدخول أو أنشئ حسابًا مجانيًا للمتابعة.",
  "Sign In": "تسجيل الدخول", "Sign in": "تسجيل الدخول", "Create Account": "إنشاء حساب", "Create account": "أنشئ حسابًا", "Cannot reach the server right now.": "تعذّر الوصول إلى الخادم الآن.",
  "Language": "اللغة", "Main navigation": "القائمة الرئيسية", "Mobile navigation": "قائمة الهاتف",
  "Student": "طالب", "Parent": "ولي أمر", "Teacher": "معلّم", "Admin": "مسؤول", "Super Admin": "المسؤول الأعلى", "Finance": "المالية",
  "Support": "الدعم", "Reviewer": "مراجع", "Contributor": "مساهم", "Member": "عضو",
  "Something went wrong. Please try again.": "حدث خطأ ما. يرجى المحاولة مرة أخرى.",
  "Learn Smarter.": "تعلّم بذكاء.", "Practice More.": "تدرّب أكثر.", "Achieve More.": "حقّق المزيد.",
  "Learn Smarter. Practice More. Achieve More.": "تعلّم بذكاء. تدرّب أكثر. حقّق المزيد.",
  "AI practice for English, Arabic and Amharic, plus Ethiopian school learning for Grades 1–12.": "تدريب بالذكاء الاصطناعي على الإنجليزية والعربية والأمهرية، مع التعليم المدرسي الإثيوبي للصفوف 1–12.",
  "Practise anytime": "تدرّب في أي وقت", "Grades 1–12": "الصفوف 1–12", "Amharic help": "مساعدة بالأمهرية", "Explanations in Amharic": "شروح بالأمهرية",
  "Continue learning": "تابع التعلّم", "Get Started": "ابدأ الآن", "No ads.": "بلا إعلانات.", "Read the Student Help Center": "اقرأ مركز مساعدة الطلاب",
  "Welcome back,": "مرحبًا بعودتك،", "Learn Languages. Excel in School.": "تعلّم اللغات. تفوّق في المدرسة.", "Achieve More with AI.": "حقّق المزيد مع الذكاء الاصطناعي.",
  "AI tutoring for English, Arabic and Amharic, with Ethiopian school subjects (Grades 1–12), human tutors and exam practice.":
    "تعليم بالذكاء الاصطناعي للإنجليزية والعربية والأمهرية، مع المواد الدراسية الإثيوبية (الصفوف 1–12) ومدرسين حقيقيين وتدريب على الامتحانات.",
  "Start AI Tutor": "ابدأ مع المعلم الذكي", "Start Learning Free": "ابدأ التعلّم مجانًا", "How it works": "كيف يعمل",
  "Learn a Language": "تعلّم لغة", "See all": "عرض الكل",
  "English": "الإنجليزية", "Arabic": "العربية", "Amharic": "الأمهرية", "Siltigna": "السلطية",
  "Speaking, grammar, reading & writing": "المحادثة والقواعد والقراءة والكتابة", "Read, write & speak": "القراءة والكتابة والمحادثة",
  "Words & proverbs checked by native speakers": "كلمات وأمثال يراجعها متحدثون أصليون",
  "Ethiopian School Learning": "التعليم المدرسي الإثيوبي", "Study by grade, subject and textbook.": "ادرس حسب الصف والمادة والكتاب المدرسي.",
  "Grade {n}": "الصف {n}", "Popular Subjects": "المواد الشائعة",
  "Mathematics": "الرياضيات", "Science": "العلوم", "Biology": "الأحياء", "Geography": "الجغرافيا", "Civics": "التربية المدنية", "ICT": "تقنية المعلومات",
  "My Family": "عائلتي", "Add children, set learning limits and see their practice.": "أضف أطفالك، وحدّد حدود التعلّم، وتابع تدريبهم.",
  "New here? Read the Student Help Center": "جديد هنا؟ اقرأ مركز مساعدة الطلاب",
  "How to use the AI tutor, learn well and stay safe online.": "كيف تستخدم المعلم الذكي، وتتعلّم جيدًا، وتبقى آمنًا على الإنترنت.",
  "Exam Preparation": "التحضير للامتحانات", "Practice tests, mock exams and feedback.": "اختبارات تدريبية وامتحانات تجريبية وملاحظات.",
  "Competitions": "المسابقات", "Math, science, English and coding challenges.": "تحديات في الرياضيات والعلوم والإنجليزية والبرمجة.",
  "Parent Control": "رقابة الوالدين", "Add children, set limits and see their AI practice.": "أضف أطفالك، وحدّد الحدود، وتابع تدريبهم مع الذكاء الاصطناعي.",
  "Textbooks & Practice": "الكتب المدرسية والتدريب", "Licensed curriculum books with AI help, chapter by chapter.": "كتب المنهج المرخّصة مع مساعدة الذكاء الاصطناعي، فصلًا بفصل.",
  "Progress & Reports": "التقدّم والتقارير", "Track learning, results and improvement.": "تابع التعلّم والنتائج والتحسّن.",
  "AI Tutor — Practice Now": "المعلم الذكي — تدرّب الآن", "Chat, get grammar feedback and learn at your own pace.": "تحدّث، واحصل على ملاحظات في القواعد، وتعلّم بالسرعة التي تناسبك.",
  "Human Tutors": "مدرسون حقيقيون", "Verified tutors": "مدرسون موثّقون", "Flexible scheduling": "مواعيد مرنة",
  "Parent approval for children": "موافقة ولي الأمر للأطفال", "Find a tutor": "ابحث عن مدرس",
  "My Learning Progress": "تقدّمي في التعلّم", "Sign in to save your practice and follow your progress.": "سجّل الدخول لحفظ تدريبك ومتابعة تقدّمك.",
  "{earned} of {total} badges · See my progress": "{earned} من {total} شارات · عرض تقدّمي",
  "Learn today to start a streak.": "تعلّم اليوم لتبدأ سلسلة أيام متتالية.", "{n}-day streak.": "سلسلة {n} أيام متتالية.",
  "You learned today.": "لقد تعلّمت اليوم.", "Learn today to keep it going.": "تعلّم اليوم لتستمر السلسلة.",
  "Choose how you want to practise today.": "اختر كيف تريد أن تتدرّب اليوم.",
  "Conversation practice": "تدريب المحادثة", "Chat with the AI tutor in English, Arabic or Amharic.": "تحدّث مع المعلم الذكي بالإنجليزية أو العربية أو الأمهرية.",
  "Grammar feedback": "ملاحظات القواعد", "Get corrections, simple explanations and tips.": "احصل على تصحيحات وشروح بسيطة ونصائح.",
  "Vocabulary builder": "بناء المفردات", "5 new words with meanings, examples and read-aloud.": "5 كلمات جديدة مع المعاني والأمثلة والقراءة بصوت عالٍ.", "Practise words": "تدرّب على الكلمات",
  "Grammar quiz": "اختبار القواعد", "One question at a time, checked straight away.": "سؤال واحد في كل مرة، يُصحَّح فورًا.", "Start quiz": "ابدأ الاختبار",
  "Speaking practice": "تدريب التحدّث",
  "Talk to the AI tutor with your microphone instead of typing. (Pronunciation scoring is not available yet.)": "تحدّث مع المعلم الذكي بالميكروفون بدل الكتابة. (تقييم النطق غير متاح بعد.)",
  "Start speaking": "ابدأ التحدّث", "Listening lab": "مختبر الاستماع", "Your device reads a short story aloud; answer 3 questions.": "يقرأ جهازك قصة قصيرة بصوت عالٍ، ثم أجب عن 3 أسئلة.",
  "Start listening": "ابدأ الاستماع", "Maths, science, English and coding challenges. One try, ranked results.": "تحديات في الرياضيات والعلوم والإنجليزية والبرمجة. محاولة واحدة ونتائج مرتّبة.",
  "See competitions": "عرض المسابقات", "Siltigna words & proverbs": "كلمات وأمثال السلطية",
  "Checked words, proverbs and a quiz. Native speakers can suggest words.": "كلمات وأمثال مُراجَعة واختبار. يمكن للمتحدثين الأصليين اقتراح كلمات.",
  "Open Siltigna": "افتح السلطية", "Start with AI Tutor": "ابدأ مع المعلم الذكي", "Not available yet": "غير متاح بعد",
  "Email or username": "البريد الإلكتروني أو اسم المستخدم", "Children whose parent made their account use their username.": "الأطفال الذين أنشأ ولي أمرهم حسابهم يستخدمون اسم المستخدم.",
  "Password": "كلمة المرور", "Your password": "كلمة المرور", "Forgot password?": "نسيت كلمة المرور؟", "No account yet?": "ليس لديك حساب؟",
  "Free to start. No card needed.": "ابدأ مجانًا. لا حاجة إلى بطاقة.", "Full name": "الاسم الكامل", "Your full name": "اسمك الكامل", "Email address": "البريد الإلكتروني",
  "At least 10 characters": "10 أحرف على الأقل", "Use 10+ characters with letters and numbers.": "استخدم 10 أحرف أو أكثر تتضمن حروفًا وأرقامًا.",
  "I am a": "أنا", "Parent / Guardian": "ولي أمر / وصي", "Date of birth": "تاريخ الميلاد", "We use this to keep younger students safe.": "نستخدم هذا للحفاظ على سلامة الطلاب الأصغر سنًّا.",
  "Students under 13 need a parent to create their account. Ask your parent to sign up as a Parent and add you from their Family page.":
    "يحتاج الطلاب دون 13 عامًا إلى ولي أمر لإنشاء حسابهم. اطلب من ولي أمرك التسجيل كولي أمر وإضافتك من صفحة العائلة.",
  "Parent accounts are for adults (18 or older).": "حسابات أولياء الأمور للبالغين (18 عامًا أو أكثر).",
  "Parent or guardian's email": "البريد الإلكتروني لولي الأمر أو الوصي",
  "We will ask them to approve your account. You can use the AI tutor after they approve.": "سنطلب منه الموافقة على حسابك. يمكنك استخدام المعلم الذكي بعد موافقته.",
  "Grade (optional)": "الصف (اختياري)", "Not in school / prefer not to say": "لست في المدرسة / أفضّل عدم الإجابة",
  "I speak": "أتحدث", "I want to learn": "أريد أن أتعلّم",
  "Want to teach on Lisan? Create an account, then apply on the Teach page.": "هل تريد التدريس على لسان؟ أنشئ حسابًا، ثم قدّم طلبك من صفحة التدريس.",
  "By creating an account you agree to our terms of use and privacy policy.": "بإنشاء حساب فإنك توافق على شروط الاستخدام وسياسة الخصوصية.",
  "Terms of use": "شروط الاستخدام", "Privacy policy": "سياسة الخصوصية", "Already have an account?": "لديك حساب بالفعل؟",
  "Verify your email": "تأكيد بريدك الإلكتروني", "This keeps your account safe.": "هذا يحافظ على أمان حسابك.",
  "Your email is verified. You can now use the AI tutor.": "تم تأكيد بريدك الإلكتروني. يمكنك الآن استخدام المعلم الذكي.", "Your email is already verified.": "بريدك الإلكتروني مؤكَّد بالفعل.",
  "Send a new link": "أرسل رابطًا جديدًا", "We sent a new link. Please check your email.": "أرسلنا رابطًا جديدًا. يرجى التحقق من بريدك.", "Continue": "متابعة",
  "Forgot Password": "نسيت كلمة المرور", "We will email you a reset link.": "سنرسل إليك رابط إعادة التعيين بالبريد الإلكتروني.",
  "Send reset link": "أرسل رابط إعادة التعيين", "Back to sign in": "العودة إلى تسجيل الدخول",
}

const DICTS: Record<Locale, Dict> = { en: {}, am: { ...am, ...am2, ...am3, ...am4, ...am5, ...am6, ...am7 }, ar: { ...ar, ...ar2, ...ar3, ...ar4, ...ar5, ...ar6, ...ar7 } }

export function translate(locale: Locale, text: string, vars?: Record<string, string | number>): string {
  let out = DICTS[locale][text] ?? text
  if (vars) for (const [k, v] of Object.entries(vars)) out = out.split(`{${k}}`).join(String(v))
  return out
}

/** For tests and the coverage report: which English keys a locale is missing. */
export function missingKeys(locale: Locale): string[] {
  return [...new Set([...Object.keys(DICTS.am), ...Object.keys(DICTS.ar)])].filter((k) => !(k in DICTS[locale]))
}
