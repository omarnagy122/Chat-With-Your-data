/* All the words in the app, in English and Egyptian Arabic.

   The English comes from the approved screens; the Arabic is the wording in the approved Arabic
   screens, so nothing reads differently from what was signed off. Backend messages that reach the
   user are mapped to these strings where we have one; anything else is shown as the server sent it. */
(function () {
  'use strict';

  var STRINGS = {
    en: {
      /* auth */
      brandLead: 'Ask questions about your own files. Nothing else is searched.',
      brandB1: 'Upload PDFs & spreadsheets up to 20 MB',
      brandB2: 'Ask questions in English or Arabic',
      brandB3: 'Answers sourced strictly from your files',

      suTitle: 'Create your account',
      email: 'Email',
      password: 'Password',
      passPh: 'Your password',
      hint: '8 characters or more',
      suBtn: 'Create account',
      suFootPre: 'Already have an account?',
      suFootLink: 'Sign in',

      siTitle: 'Sign in',
      siBtn: 'Sign in',
      siFootPre: 'New here?',
      siFootLink: 'Create an account',

      showPass: 'Show password',
      hidePass: 'Hide password',
      creating: 'Account created. Signing you in…',

      invalidEmail: 'Enter a valid email address.',
      shortPass: '8 characters or more.',
      required: 'Fill this in.',
      emailTaken: 'That email already has an account.',
      badInput: 'Enter a valid email and at least 8 characters.',
      wrongCreds: 'Email or password is wrong.',
      closed: 'This account is closed.',
      offline: 'No connection. Check your network and try again.',
      server: 'Something went wrong on the server. Try again.',

      /* shell */
      appName: 'Chat with Your Data',
      newChat: 'New chat',
      recent: 'Recent',
      navHistory: 'History',
      navFiles: 'Files',
      navSettings: 'Settings',
      untitled: 'Untitled chat',

      /* chat */
      chatTitleNew: 'New chat',
      emptyTitle: 'Ask your documents',
      emptyBody: 'Upload a PDF or a spreadsheet, then ask about it in Arabic or English.',
      uploadFile: 'Upload a file',
      chip1: 'What is the notice period in the contract?',
      chip2: 'Total sales in Q3',
      chip3: 'Who signed the 2026 agreement?',
      askPh: 'Ask about your files',
      chint: '3 questions a minute. Answers come from your files only.',
      thinking: 'Reading your files…',
      copyAnswer: 'Copy answer',
      copied: 'Copied',
      sendLabel: 'Send',
      attach: 'Attach a file',
      sources: 'Sources',
      relevance: 'Relevance',
      youLabel: 'You',
      answerLabel: 'Answer',
      questionTooLong: 'Questions are up to 4,000 characters.',
      rateLimited: 'Too many questions. 3 a minute. Try again in {s} s.',
      assistantDown: 'The assistant is unavailable right now. Your files are safe.',
      noConnection: 'No connection. Your question is saved here until you’re back.',
      sessionEnded: 'Your session ended. Sign in again.',
      signIn: 'Sign in',
      tryAgain: 'Try again',
      loadingChat: 'Loading the conversation…',
      chatNotFound: 'That conversation is gone.',
      emptyAnswer: 'The assistant returned an answer with no text.',
      unanswered: 'The assistant did not answer this one.',
      backendDetail: 'The server said: {detail}',

      /* files */
      filesTitle: 'Files',
      filesCount: '{n} files · {size}',
      filesCountOne: '1 file · {size}',
      upload: 'Upload',
      dropzone: 'Drop a PDF, XLSX or XLS here, up to 20 MB',
      colName: 'Name',
      colSize: 'Size',
      colStatus: 'Status',
      colDate: 'Uploaded',
      stReady: 'Ready',
      stIndexing: 'Indexing…',
      stFailed: 'Index failed',
      stQueued: 'Queued',
      stUploading: 'Uploading {pct}%',
      failedReason: 'The index could not be built for this file. Upload it again or check the server log.',
      noFiles: 'No files yet. Drop a PDF or a spreadsheet above.',
      uploadDone: 'Uploaded. Indexing it now.',
      dupFile: 'That file is already in your library.',
      badType: 'Only PDF, XLSX and XLS files.',
      tooBig: 'That file is over 20 MB.',
      noText: 'That file has no readable text. If it is a scan, run OCR on it first.',
      unreadable: 'That file could not be read. It may be corrupt or password protected.',
      loadingFiles: 'Loading your files…',

      /* history */
      historyTitle: 'History',
      chatsCount: '{n} chats',
      chatsCountOne: '1 chat',
      searchPh: 'Search your chats',
      today: 'Today',
      earlier: 'Earlier',
      noChats: 'No chats yet. Ask something in the chat.',
      messagesN: '{n} messages',
      messagesOne: '1 message',
      loadingHistory: 'Loading your chats…',

      /* settings */
      settingsTitle: 'Settings',
      language: 'Language',
      theme: 'Theme',
      themeLight: 'Light',
      themeDark: 'Dark',
      themeSystem: 'System',
      account: 'Account',
      signedIn: 'Signed in',
      emailUnknown: 'not stored on this device',
      signOut: 'Sign out',
      signOutSub: 'Ends this session on this device',
      noReset: 'No password reset, email verification or account deletion in this build: the backend has no endpoints for them.',
      sessionRow: 'Session',
      sessionSub: 'Access token renewed automatically, 15 minutes each',
      accessExpires: 'Access token expires in {m} min',

      /* states sheet */
      statesTitle: 'Banners and toasts',
      statesSub: 'Every message the backend can send, in the words it already uses. One sheet, reused everywhere.',
      lblOffline: 'Offline',
      lblRate: 'Rate limit',
      lbl503: '503',
      lbl401: '401',
      lblToast: 'Toast',
      lbl415: '415',
      lbl413: '413',
      lbl422: '422',
      lblLoading: 'Loading',
      lblEmpty: 'Empty',
      sz1: '84 KB',
      sz2: '3.1 MB',
      sz3: '1.2 MB',
      stOffline: 'No connection. Your question is saved here until you’re back.',
      stRate: 'Too many questions. 3 a minute. Try again in 41 s.',
      st503: 'The assistant is unavailable right now. Your files are safe.',
      st401: 'Your session ended. Sign in again.',
      st409: 'That file is already in your library.',
      st415: 'Only PDF, XLSX and XLS files.',
      st413: 'That file is over 20 MB.',
      st422: 'That file has no readable text. If it is a scan, run OCR on it first.',
      /* paging, rename, delete */
      loadMore: 'Load more',
      filesCountPartial: '{shown} of {total} files',
      chatsCountPartial: '{shown} of {total} chats',
      rename: 'Rename',
      renameFile: 'Rename file',
      renameChat: 'Rename chat',
      save: 'Save',
      cancel: 'Cancel',
      delete: 'Delete',
      deleteFileTitle: 'Delete this file?',
      deleteFileBody: 'The file and its index go away. Answers you already have keep their citations.',
      deleteChatTitle: 'Delete this chat?',
      deleteChatBody: 'The chat and every message in it go away. This cannot be undone.',
      renamed: 'Renamed',
      deleted: 'Deleted',
      nameTaken: 'Another file already has that name.',
      keepExt: 'A rename keeps the file extension ({ext}).',
      badName: 'A file name cannot be empty or contain a path.',
      renameFailed: 'Could not rename it: {detail}',
      deleteFailed: 'Could not delete it: {detail}',

      /* streaming */
      streaming: 'Writing the answer…',
      nodeRetrieve: 'Searching your files…',
      nodeGenerate: 'Writing…',
      nodeVerify: 'Checking the answer against your files…',
      answerChecked: 'Checked against your files.',
      stopped: 'Stopped. The answer was kept up to here.',

      /* password reset */
      forgotLink: 'Forgot your password?',
      forgotTitle: 'Reset your password',
      forgotBody: 'Type the email on your account. If it has one, a reset link is on its way.',
      forgotBtn: 'Send the link',
      forgotDone: 'If that address has an account, a reset link is on its way.',
      devLinkLabel: 'Development link, because the server runs with DEBUG on and the console sender. No mail is sent in that mode:',
      backToSignIn: 'Back to sign in',
      resetTitle: 'Set a new password',
      resetBody: 'Pick a new password for your account. Every session on it ends once you do.',
      newPass: 'New password',
      repeatPass: 'Repeat the password',
      passMismatch: 'The two passwords are not the same.',
      resetBtn: 'Save the new password',
      resetDone: 'Password changed. Sign in with the new one.',
      resetBadToken: 'That reset link is invalid or has expired; ask for a new one.',
      resetNoToken: 'This page needs a reset link. Ask for one from the sign-in screen.',
      statesNote: 'The same components the app uses, filled with the backend’s own messages. This page is a reference for review, not a screen in the flow.'
    },
    ar: {
      /* auth */
      brandLead: 'اسأل عن ملفاتك انت. مفيش حاجة تانية بتتفتش.',
      brandB1: 'ارفع PDF و شيتات لحد 20 ميجا',
      brandB2: 'اسأل بالعربي أو بالإنجليزي',
      brandB3: 'الإجابات من ملفاتك بس',

      suTitle: 'اعمل حسابك',
      email: 'الإيميل',
      password: 'الباسورد',
      passPh: 'الباسورد بتاعك',
      hint: '8 حروف على الأقل',
      suBtn: 'اعمل الحساب',
      suFootPre: 'عندك حساب؟',
      suFootLink: 'سجّل الدخول',

      siTitle: 'تسجيل الدخول',
      siBtn: 'دخول',
      siFootPre: 'أول مرة؟',
      siFootLink: 'اعمل حساب',

      showPass: 'ورّي الباسورد',
      hidePass: 'خبّي الباسورد',
      creating: 'اتعمل الحساب. بندخّلك…',

      invalidEmail: 'اكتب إيميل صح.',
      shortPass: '8 حروف على الأقل.',
      required: 'املأ الخانة دي.',
      emailTaken: 'الإيميل ده عليه حساب بالفعل.',
      badInput: 'اكتب إيميل صح وباسورد 8 حروف على الأقل.',
      wrongCreds: 'الإيميل أو الباسورد غلط.',
      closed: 'الحساب ده مقفول.',
      offline: 'مفيش نت. اتأكد من الاتصال وجرّب تاني.',
      server: 'حصلت مشكلة في السيرفر. جرّب تاني.',

      /* shell */
      appName: 'Chat with Your Data',
      newChat: 'محادثة جديدة',
      recent: 'آخر المحادثات',
      navHistory: 'السجل',
      navFiles: 'الملفات',
      navSettings: 'الإعدادات',
      untitled: 'محادثة من غير عنوان',

      /* chat */
      chatTitleNew: 'محادثة جديدة',
      emptyTitle: 'اسأل مستنداتك',
      emptyBody: 'ارفع PDF أو شيت، وبعدين اسأل عنه بالعربي أو الإنجليزي.',
      uploadFile: 'ارفع ملف',
      chip1: 'مدة الإخطار في العقد قد إيه؟',
      chip2: 'إجمالي مبيعات الربع التالت',
      chip3: 'مين وقّع اتفاقية 2026؟',
      askPh: 'اسأل عن ملفاتك',
      chint: '3 أسئلة في الدقيقة. الإجابات من ملفاتك بس.',
      thinking: 'بيدوّر في ملفاتك…',
      copyAnswer: 'انسخ الإجابة',
      copied: 'اتنسخت',
      sendLabel: 'ابعت',
      attach: 'ارفع ملف',
      sources: 'المصادر',
      relevance: 'مدى الصلة',
      youLabel: 'انت',
      answerLabel: 'الإجابة',
      questionTooLong: 'السؤال لحد 4,000 حرف.',
      rateLimited: 'أسئلة كتير. 3 في الدقيقة. جرّب تاني بعد {s} ثانية.',
      assistantDown: 'المساعد مش شغال دلوقتي. ملفاتك زي ما هي.',
      noConnection: 'مفيش نت. سؤالك محفوظ هنا لحد ما ترجع.',
      sessionEnded: 'انتهت الجلسة. سجّل الدخول تاني.',
      signIn: 'سجّل الدخول',
      tryAgain: 'جرّب تاني',
      loadingChat: 'بنجيب المحادثة…',
      chatNotFound: 'المحادثة دي مش موجودة.',
      emptyAnswer: 'المساعد رجّع إجابة من غير نص.',
      unanswered: 'المساعد مردّش على السؤال ده.',
      backendDetail: 'السيرفر قال: {detail}',

      /* files */
      filesTitle: 'الملفات',
      filesCountTwo: 'ملفين · {size}',
      filesCount: '{n} ملفات · {size}',
      filesCountMany: '{n} ملف · {size}',
      filesCountOne: 'ملف واحد · {size}',
      upload: 'ارفع',
      dropzone: 'اسحب PDF أو XLSX أو XLS هنا، لحد 20 ميجا',
      colName: 'الاسم',
      colSize: 'الحجم',
      colStatus: 'الحالة',
      colDate: 'التاريخ',
      stReady: 'جاهز',
      stIndexing: 'جاري الفهرسة…',
      stFailed: 'الفهرسة فشلت',
      stQueued: 'في الطابور',
      stUploading: 'بيترفع {pct}%',
      failedReason: 'الفهرسة مبتتمش له. ارفعه تاني أو بص على لوج السيرفر.',
      noFiles: 'مفيش ملفات لسه. اسحب PDF أو شيت فوق.',
      uploadDone: 'اترفع، وبيفهرس دلوقتي.',
      dupFile: 'الملف ده عندك بالفعل.',
      badType: 'بنقبل PDF و XLSX و XLS بس.',
      tooBig: 'الملف أكبر من 20 ميجا.',
      noText: 'مفيش نص مقروء في الملف ده. لو سكان، اعمله OCR الأول.',
      unreadable: 'الملف ده مش مقروء. ممكن يكون تالف أو متحمي بباسورد.',
      loadingFiles: 'بنجيب ملفاتك…',

      /* history */
      historyTitle: 'السجل',
      chatsCountTwo: 'محادثتين',
      chatsCount: '{n} محادثات',
      chatsCountMany: '{n} محادثة',
      chatsCountOne: 'محادثة واحدة',
      searchPh: 'دوّر في محادثاتك',
      today: 'النهاردة',
      earlier: 'أقدم',
      noChats: 'مفيش محادثات لسه. اسأل حاجة في الشات.',
      messagesNTwo: 'رسالتين',
      messagesN: '{n} رسايل',
      messagesNMany: '{n} رسالة',
      messagesOne: 'رسالة واحدة',
      loadingHistory: 'بنجيب محادثاتك…',

      /* settings */
      settingsTitle: 'الإعدادات',
      language: 'اللغة',
      theme: 'المظهر',
      themeLight: 'فاتح',
      themeDark: 'غامق',
      themeSystem: 'زي النظام',
      account: 'الحساب',
      signedIn: 'مسجّل الدخول',
      emailUnknown: 'مش محفوظ على الجهاز ده',
      signOut: 'تسجيل الخروج',
      signOutSub: 'بيقفل الجلسة على الجهاز ده',
      noReset: 'مفيش استرجاع باسورد ولا تأكيد إيميل ولا حذف حساب في النسخة دي، لأن السيرفر مش بيوفّرها.',
      sessionRow: 'الجلسة',
      sessionSub: 'توكن الدخول بيتبدّل لوحده، كل 15 دقيقة',
      accessExpires: 'التوكن بينتهي بعد {m} دقيقة',

      /* states sheet */
      statesTitle: 'الرسائل والتنبيهات',
      statesSub: 'كل رسالة ممكن تيجي من السيرفر، بنفس الكلام اللي بيستخدمه. شيت واحد بيتكرر في كل حاجة.',
      lblOffline: 'من غير نت',
      lblRate: 'حد الأسئلة',
      lbl503: '503',
      lbl401: '401',
      lblToast: 'تنبيه',
      lbl415: '415',
      lbl413: '413',
      lbl422: '422',
      lblLoading: 'تحميل',
      lblEmpty: 'فاضي',
      sz1: '84 كيلو',
      sz2: '3.1 ميجا',
      sz3: '1.2 ميجا',
      stOffline: 'مفيش نت. سؤالك محفوظ هنا لحد ما ترجع.',
      stRate: 'أسئلة كتير. 3 في الدقيقة. جرّب تاني بعد 41 ثانية.',
      st503: 'المساعد مش شغال دلوقتي. ملفاتك زي ما هي.',
      st401: 'انتهت الجلسة. سجّل الدخول تاني.',
      st409: 'الملف ده عندك بالفعل.',
      st415: 'بنقبل PDF و XLSX و XLS بس.',
      st413: 'الملف أكبر من 20 ميجا.',
      st422: 'مفيش نص مقروء في الملف ده. لو سكان، اعمله OCR الأول.',
      /* paging, rename, delete */
      loadMore: 'اعرض أكتر',
      filesCountPartial: '{shown} من {total} ملف',
      chatsCountPartial: '{shown} من {total} محادثة',
      rename: 'غيّر الاسم',
      renameFile: 'غيّر اسم الملف',
      renameChat: 'غيّر اسم المحادثة',
      save: 'احفظ',
      cancel: 'إلغاء',
      delete: 'امسح',
      deleteFileTitle: 'تمسح الملف ده؟',
      deleteFileBody: 'الملف والفهرسة بتاعته بيتمسحوا. الإجابات اللي وصلتك خلاص بتفضل زي ما هي.',
      deleteChatTitle: 'تمسح المحادثة دي؟',
      deleteChatBody: 'المحادثة وكل رسايلها بيتمسحوا. مش هينفع ترجعهم تاني.',
      renamed: 'الاسم اتغيّر',
      deleted: 'اتمسح',
      nameTaken: 'في ملف تاني بنفس الاسم.',
      keepExt: 'الاسم الجديد لازم يسيب الامتداد زي ما هو ({ext}).',
      badName: 'اسم الملف مش فاضي ومفيهوش مسار.',
      renameFailed: 'معرفتش أغيّر الاسم: {detail}',
      deleteFailed: 'معرفتش أمسحه: {detail}',

      /* streaming */
      streaming: 'بيكتب الإجابة…',
      nodeRetrieve: 'بيدوّر في ملفاتك…',
      nodeGenerate: 'بيكتب…',
      nodeVerify: 'بيتأكد من الإجابة على ملفاتك…',
      answerChecked: 'اتأكدت على ملفاتك.',
      stopped: 'وقفت. الإجابة اتحفظت لحد هنا.',

      /* password reset */
      forgotLink: 'نسيت الباسورد؟',
      forgotTitle: 'استرجع الباسورد',
      forgotBody: 'اكتب الإيميل اللي على حسابك. لو ليه حساب، لينك الاسترجاع جاي.',
      forgotBtn: 'ابعت اللينك',
      forgotDone: 'لو الإيميل ده ليه حساب، لينك الاسترجاع جاي.',
      devLinkLabel: 'لينك للتجربة، لأن السيرفر شغال بـ DEBUG والـ sender console. الإيميل مش بيتبعت في الوضع ده:',
      backToSignIn: 'رجوع لتسجيل الدخول',
      resetTitle: 'حط باسورد جديد',
      resetBody: 'اختار باسورد جديد لحسابك. كل الجلسات المفتوحة بتتقفل بعدها.',
      newPass: 'الباسورد الجديد',
      repeatPass: 'كرر الباسورد',
      passMismatch: 'الباسوردين مش زي بعض.',
      resetBtn: 'احفظ الباسورد الجديد',
      resetDone: 'الباسورد اتغيّر. سجّل الدخول بالجديد.',
      resetBadToken: 'لينك الاسترجاع مش صالح أو انتهت مدته، اطلب واحد جديد.',
      resetNoToken: 'الصفحة دي محتاجة لينك استرجاع. اطلبه من شاشة الدخول.',
      statesNote: 'نفس المكوّنات اللي التطبيق بيستخدمها، بنفس رسائل السيرفر. الصفحة دي مرجع للمراجعة، مش شاشة في التطبيق.'
    }
  };

  var lang = 'en';

  function setLang(next) {
    lang = next === 'ar' ? 'ar' : 'en';
    document.documentElement.lang = lang;
  }

  /* t('messagesN', {n: 4}) fills {n}. A missing key falls back to English, then to the key. */
  function t(key, vars) {
    var table = STRINGS[lang] || STRINGS.en;
    var text = Object.prototype.hasOwnProperty.call(table, key)
      ? table[key]
      : (Object.prototype.hasOwnProperty.call(STRINGS.en, key) ? STRINGS.en[key] : key);
    if (vars) {
      text = text.replace(/\{(\w+)\}/g, function (match, name) {
        return Object.prototype.hasOwnProperty.call(vars, name) ? String(vars[name]) : match;
      });
    }
    return text;
  }

  /* Fills every [data-i18n], [data-i18n-ph] and [data-i18n-aria] node from the table.
     The English text is already in the HTML, so a JS failure still leaves a readable page. */
  function applyI18n() {
    var nodes = document.querySelectorAll('[data-i18n]');
    for (var i = 0; i < nodes.length; i++) nodes[i].textContent = t(nodes[i].getAttribute('data-i18n'));

    var phs = document.querySelectorAll('[data-i18n-ph]');
    for (var j = 0; j < phs.length; j++) phs[j].placeholder = t(phs[j].getAttribute('data-i18n-ph'));

    var arias = document.querySelectorAll('[data-i18n-aria]');
    for (var k = 0; k < arias.length; k++) arias[k].setAttribute('aria-label', t(arias[k].getAttribute('data-i18n-aria')));

    var key = document.body && document.body.getAttribute('data-title-key');
    if (key) document.title = t(key) + ' · Chat with Your Data';
  }

  /* count('filesCount', 4, {size: '1.2 MB'}) picks the Arabic form for the number:
     1 -> One, 2 -> Two, 3..10 -> the base key, 11+ -> Many. English only splits 1 from the rest. */
  function count(base, n, vars) {
    var value = Number(n) || 0;
    var key = base;
    if (value === 1) key = base + 'One';
    else if (lang === 'ar' && value === 2) key = base + 'Two';
    else if (lang === 'ar' && value >= 11) key = base + 'Many';
    var table = STRINGS[lang] || STRINGS.en;
    if (!Object.prototype.hasOwnProperty.call(table, key)) key = base;
    var merged = {};
    if (vars) Object.keys(vars).forEach(function (k) { merged[k] = vars[k]; });
    merged.n = value;
    return t(key, merged);
  }

  window.i18n = {
    t: t,
    count: count,
    setLang: setLang,
    applyI18n: applyI18n,
    get lang() { return lang; }
  };
})();
