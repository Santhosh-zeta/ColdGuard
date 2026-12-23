/**
 * ColdGuard Tamil (தமிழ்) translations
 * Reviewed for medical accuracy in cold chain / immunisation context
 */
export default {
  // App-wide
  appName: "ColdGuard",
  appTagline: "தடுப்பூசி வலிமை மதிப்பீட்டாளர்",

  // Input screen
  inputTitle: "தடுப்பூசி விவரங்களை உள்ளிடவும்",
  vaccineType: "தடுப்பூசி வகை",
  selectVaccine: "ஒரு தடுப்பூசியை தேர்ந்தெடுக்கவும்…",
  initialPotency: "ஆரம்ப வலிமை (%)",
  temperatureLog: "வெப்பநிலை பதிவு",
  addReading: "வாசிப்பு சேர்க்கவும்",
  removeReading: "நீக்கு",
  temperatureC: "வெப்பநிலை (°C)",
  timestampLabel: "தேதி & நேரம்",
  analyseButton: "வலிமையை பகுப்பாய்வு செய்யவும்",
  clearForm: "படிவத்தை அழிக்கவும்",
  uploadCSV: "CSV பதிவேற்றம்",
  manualEntry: "கைமுறை உள்ளீடு",
  minReadingsError: "குறைந்தது 2 வெப்பநிலை வாசிப்புகள் தேவை.",
  invalidTempError: "வெப்பநிலை −30°C முதல் 60°C வரை இருக்க வேண்டும்.",
  addRow: "வாசிப்பு சேர்க்கவும்",
  analyze: "வலிமையை பகுப்பாய்வு செய்யவும்",
  needTwoReadings: "குறைந்தது 2 வெப்பநிலை வாசிப்புகள் தேவை.",
  invalidData: "சரியான தேதி மற்றும் வெப்பநிலை மதிப்புகளை உள்ளிடவும்.",
  formatHint: "ISO நேர முத்திரை மற்றும் °C இல் வெப்பநிலையை உள்ளிடவும்",
  error: "பிழை",

  // Processing screen
  processingTitle: "பகுப்பாய்வு செய்கிறது…",
  analyzing: "பகுப்பாய்வு செய்கிறது…",
  processingMessage: "பேசியன் மான்டே-கார்லோ உருவகப்படுத்துதல் இயங்குகிறது. தயவுசெய்து காத்திருங்கள்.",
  runningMonteCarlo: "பேசியன் மான்டே-கார்லோ உருவகப்படுத்துதல் இயங்குகிறது. தயவுசெய்து காத்திருங்கள்.",
  stepArrhenius: "அர்ரேனியஸ் இயக்கவியல் கணக்கிடுகிறது",
  stepMonteCarlo: "மான்டே-கார்லோ மாதிரி இயங்குகிறது",
  stepDecision: "முடிவை உருவாக்குகிறது",

  // Results screen
  resultsTitle: "பகுப்பாய்வு முடிவுகள்",
  vaccine: "தடுப்பூசி",
  decision: "முடிவு",
  use: "பயன்படுத்தவும்",
  investigate: "விசாரணை செய்யவும்",
  discard: "நிராகரிக்கவும்",
  estimatedPotency: "மதிப்பிடப்பட்ட வலிமை",
  confidenceInterval: "90% நம்பகமான இடைவெளி",
  confidence: "நம்பகத்தன்மை",
  primaryCause: "முதன்மை சிதைவு காரணம்",
  explanation: "விளக்கம்",
  auditHash: "தணிக்கை குறியீடு",
  downloadReport: "அறிக்கையை பதிவிறக்கவும்",
  analyseAnother: "மற்றொரு தடுப்பூசியை பகுப்பாய்வு செய்யவும்",
  potencyEstimate: "மதிப்பிடப்பட்ட வலிமை",
  ci90: "90% நம்பகமான இடைவெளி",
  analyzeAnother: "மற்றொரு தடுப்பூசியை பகுப்பாய்வு செய்யவும்",
  details: "விவரங்கள்",
  mean: "சராசரி மதிப்பீடு",
  probAboveThreshold: "குறைந்தபட்ச வரம்புக்கு மேல் நிகழ்தகவு",
  temperatureHistory: "வெப்பநிலை வரலாறு",
  mktLabel: "சராசரி இயக்க வெப்பநிலை",
  freezeWarning: "உறைபனி நிகழ்வு கண்டறியப்பட்டது!",
  freezeSensitiveWarning: "இந்த தடுப்பூசி உறைபனிக்கு உணர்திறன் கொண்டது. குலுக்கல் சோதனையை சரிபார்க்கவும்.",

  // Decision banners
  useMessage: "இந்த தடுப்பூசி வலிமையாக இருப்பதாக மதிப்பிடப்படுகிறது. பயன்படுத்துவது பாதுகாப்பானது.",
  investigateMessage: "பயன்படுத்துவதற்கு முன் மேலும் விசாரணை பரிந்துரைக்கப்படுகிறது.",
  discardMessage: "இந்த தடுப்பூசி குறைந்தபட்ச வலிமையை பூர்த்தி செய்யாது. பயன்படுத்த வேண்டாம்.",

  // Chart labels
  tempHistoryTitle: "வெப்பநிலை வரலாறு",
  potencyDistTitle: "வலிமை விநியோகம்",
  tempAxisLabel: "வெப்பநிலை (°C)",
  timeAxisLabel: "நேரம்",
  potencyAxisLabel: "வலிமை (%)",
  minPotencyLine: "குறைந்தபட்ச வரம்பு",
  meanPotencyLine: "சராசரி மதிப்பீடு",

  // Vaccine names
  vaccines: {
    DPT: "டிபிடி (தொண்டை அழற்சி-கக்குவான்-தொடுகடி)",
    OPV: "வாய்வழி போலியோ தடுப்பூசி",
    MMR: "தட்டம்மை-காணாமுத்து-ருபெல்லா",
    BCG: "பாசிலஸ் கால்மட்-குவேரின்",
    HepB: "ஹெபடைடிஸ் பி",
    IPV: "செயலிழக்கப்பட்ட போலியோ தடுப்பூசி",
    Rotavirus: "ரோட்டாவைரஸ் தடுப்பூசி",
    PCV: "நுமோகாக்கல் இணைப்பு தடுப்பூசி",
    YF: "மஞ்சள் காய்ச்சல் தடுப்பூசி",
    JE: "ஜப்பானிய மூளை அழற்சி தடுப்பூசி",
    Typhoid: "டைபாய்டு (Vi பாலிசாக்கரைடு) தடுப்பூசி",
    MenA: "மூளைக்காய்ச்சல் A (MenA) இணைப்பு தடுப்பூசி",
  },

  // Errors
  errorGeneric: "ஒரு பிழை ஏற்பட்டது. மீண்டும் முயற்சிக்கவும்.",
  errorNetwork: "நெட்வொர்க் பிழை. உங்கள் இணைப்பை சரிபார்க்கவும்.",

  // Logger step, QR import, charts and navigation
  stepLogger: "லாகர் (விருப்பத்தேர்வு)",
  scanHint: "வாசிப்புகளை நிரப்ப லாகரின் QR குறியீட்டை ஸ்கேன் செய்யவும், அல்லது படி 3 இல் உள்ளிடவும்.",
  loggerId: "லாகர் ஐடி",
  loggerIdPlaceholder: "லாகர் ஐடியை உள்ளிடவும்",
  scanLogger: "லாகரை ஸ்கேன் செய்யவும்",
  cancel: "ரத்து செய்",
  cameraPermissionTitle: "கேமரா அனுமதி",
  cameraPermissionMessage: "லாகரை ஸ்கேன் செய்ய கேமரா அனுமதி தேவை. லாகர் ஐடியை நீங்களே உள்ளிடலாம்.",
  qrUnrecognisedTitle: "அடையாளம் காணப்படாத QR குறியீடு",
  qrUnrecognisedMessage: "இந்த QR குறியீடு அறியப்பட்ட லாகர் வடிவத்தில் இல்லை.",
  qrInvalidTitle: "தவறான லாகர் தரவு",
  qrInvalidMessage: "இந்த QR குறியீட்டின் லாகர் தரவில் சில வாசிப்புகள் விடுபட்டுள்ளன, தவறாக உள்ளன அல்லது வரிசை மாறியுள்ளன.",
  qrImportedTitle: "லாகர் தரவு இறக்குமதி செய்யப்பட்டது",
  qrImportedMessage: "{count} வாசிப்புகள் இறக்குமதி செய்யப்பட்டன. பகுப்பாய்வுக்கு முன் தடுப்பூசி வகையைச் சரிபார்க்கவும்.",
  readingsCount: "{count} வாசிப்புகள்",
  timelineNormal: "இயல்பு (≤8°C)",
  timelineExcursion: "வரம்பு மீறல் (>8°C)",
  backToReadings: "வாசிப்புகளுக்குத் திரும்பு",
  changeLanguage: "மொழியை மாற்று",
};
