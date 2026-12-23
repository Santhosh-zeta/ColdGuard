/**
 * ColdGuard Bengali (বাংলা) translations
 * Reviewed for medical accuracy in cold chain / immunisation context
 */
export default {
  // App-wide
  appName: "ColdGuard",
  appTagline: "ভ্যাকসিন শক্তি মূল্যায়নকারী",

  // Input screen
  inputTitle: "ভ্যাকসিনের বিবরণ লিখুন",
  vaccineType: "ভ্যাকসিনের ধরন",
  selectVaccine: "একটি ভ্যাকসিন বেছে নিন…",
  initialPotency: "প্রাথমিক শক্তি (%)",
  temperatureLog: "তাপমাত্রার লগ",
  addReading: "পাঠ যোগ করুন",
  removeReading: "সরান",
  temperatureC: "তাপমাত্রা (°C)",
  timestampLabel: "তারিখ ও সময়",
  analyseButton: "শক্তি বিশ্লেষণ করুন",
  clearForm: "ফর্ম মুছুন",
  uploadCSV: "CSV আপলোড করুন",
  manualEntry: "ম্যানুয়াল এন্ট্রি",
  minReadingsError: "কমপক্ষে ২টি তাপমাত্রা পাঠ প্রয়োজন।",
  invalidTempError: "তাপমাত্রা −30°C থেকে 60°C এর মধ্যে হতে হবে।",
  addRow: "পাঠ যোগ করুন",
  analyze: "শক্তি বিশ্লেষণ করুন",
  needTwoReadings: "কমপক্ষে ২টি তাপমাত্রা পাঠ প্রয়োজন।",
  invalidData: "সঠিক তারিখ ও তাপমাত্রার মান লিখুন।",
  formatHint: "ISO টাইমস্ট্যাম্প ও °C-এ তাপমাত্রা লিখুন",
  error: "ত্রুটি",

  // Processing screen
  processingTitle: "বিশ্লেষণ চলছে…",
  analyzing: "বিশ্লেষণ চলছে…",
  processingMessage: "বেয়েসিয়ান মন্টে-কার্লো সিমুলেশন চালানো হচ্ছে। অনুগ্রহ করে অপেক্ষা করুন।",
  runningMonteCarlo: "বেয়েসিয়ান মন্টে-কার্লো সিমুলেশন চালানো হচ্ছে। অনুগ্রহ করে অপেক্ষা করুন।",
  stepArrhenius: "অ্যারেনিয়াস গতিবিদ্যা গণনা করা হচ্ছে",
  stepMonteCarlo: "মন্টে-কার্লো স্যাম্পলিং চালানো হচ্ছে",
  stepDecision: "সিদ্ধান্ত তৈরি করা হচ্ছে",

  // Results screen
  resultsTitle: "বিশ্লেষণের ফলাফল",
  vaccine: "ভ্যাকসিন",
  decision: "সিদ্ধান্ত",
  use: "ব্যবহার করুন",
  investigate: "তদন্ত করুন",
  discard: "বাতিল করুন",
  estimatedPotency: "আনুমানিক শক্তি",
  confidenceInterval: "৯০% বিশ্বাস্যতা ব্যবধান",
  confidence: "বিশ্বাস্যতা",
  primaryCause: "প্রধান অবক্ষয়ের কারণ",
  explanation: "ব্যাখ্যা",
  auditHash: "অডিট হ্যাশ",
  downloadReport: "রিপোর্ট ডাউনলোড করুন",
  analyseAnother: "আরেকটি ভ্যাকসিন বিশ্লেষণ করুন",
  potencyEstimate: "আনুমানিক শক্তি",
  ci90: "৯০% বিশ্বাস্যতা ব্যবধান",
  analyzeAnother: "আরেকটি ভ্যাকসিন বিশ্লেষণ করুন",
  details: "বিস্তারিত",
  mean: "গড় অনুমান",
  probAboveThreshold: "ন্যূনতম সীমার উপরে সম্ভাব্যতা",
  temperatureHistory: "তাপমাত্রার ইতিহাস",
  mktLabel: "মিন কাইনেটিক তাপমাত্রা",
  freezeWarning: "ফ্রিজ ইভেন্ট সনাক্ত হয়েছে!",
  freezeSensitiveWarning: "এই ভ্যাকসিন হিমায়নে সংবেদনশীল। শেক টেস্ট পরীক্ষা করুন।",

  // Decision banners
  useMessage: "এই ভ্যাকসিনটি কার্যকর বলে অনুমান করা হয়েছে। ব্যবহার করা নিরাপদ।",
  investigateMessage: "ব্যবহারের আগে আরও তদন্তের পরামর্শ দেওয়া হচ্ছে।",
  discardMessage: "এই ভ্যাকসিনটি সম্ভবত ন্যূনতম শক্তি পূরণ করে না। ব্যবহার করবেন না।",

  // Chart labels
  tempHistoryTitle: "তাপমাত্রার ইতিহাস",
  potencyDistTitle: "শক্তি বিতরণ",
  tempAxisLabel: "তাপমাত্রা (°C)",
  timeAxisLabel: "সময়",
  potencyAxisLabel: "শক্তি (%)",
  minPotencyLine: "ন্যূনতম সীমা",
  meanPotencyLine: "গড় অনুমান",

  // Vaccine names
  vaccines: {
    DPT: "ডিপিটি (ডিফথেরিয়া-পারটুসিস-টিটেনাস)",
    OPV: "ওরাল পোলিও ভ্যাকসিন",
    MMR: "মিজেলস-মাম্পস-রুবেলা",
    BCG: "ব্যাসিলাস ক্যালমেট-গুয়েরিন",
    HepB: "হেপাটাইটিস বি",
    IPV: "নিষ্ক্রিয় পোলিও ভ্যাকসিন",
    Rotavirus: "রোটাভাইরাস ভ্যাকসিন",
    PCV: "নিউমোকক্কাল কনজুগেট ভ্যাকসিন",
    YF: "ইয়েলো ফিভার ভ্যাকসিন",
    JE: "জাপানিজ এনসেফালাইটিস ভ্যাকসিন",
    Typhoid: "টাইফয়েড (Vi পলিস্যাকারাইড) ভ্যাকসিন",
    MenA: "মেনিনজাইটিস A (MenA) কনজুগেট ভ্যাকসিন",
  },

  // Errors
  errorGeneric: "একটি ত্রুটি হয়েছে। আবার চেষ্টা করুন।",
  errorNetwork: "নেটওয়ার্ক ত্রুটি। আপনার সংযোগ পরীক্ষা করুন।",

  // Logger step, QR import, charts and navigation
  stepLogger: "লগার (ঐচ্ছিক)",
  scanHint: "পাঠগুলি পূরণ করতে লগারের QR কোড স্ক্যান করুন, অথবা ধাপ ৩-এ লিখুন।",
  loggerId: "লগার আইডি",
  loggerIdPlaceholder: "লগার আইডি লিখুন",
  scanLogger: "লগার স্ক্যান করুন",
  cancel: "বাতিল",
  cameraPermissionTitle: "ক্যামেরার অনুমতি",
  cameraPermissionMessage: "লগার স্ক্যান করতে ক্যামেরার অনুমতি প্রয়োজন। আপনি লগার আইডি নিজে হাতেও লিখতে পারেন।",
  qrUnrecognisedTitle: "অচেনা QR কোড",
  qrUnrecognisedMessage: "এই QR কোডটি কোনো স্বীকৃত লগার ফরম্যাটের নয়।",
  qrInvalidTitle: "অবৈধ লগার ডেটা",
  qrInvalidMessage: "এই QR কোডের লগার ডেটায় কিছু পাঠ অনুপস্থিত, ভুল বা ক্রমের বাইরে আছে।",
  qrImportedTitle: "লগার ডেটা আমদানি হয়েছে",
  qrImportedMessage: "{count}টি পাঠ আমদানি করা হয়েছে। বিশ্লেষণের আগে ভ্যাকসিনের ধরন যাচাই করুন।",
  readingsCount: "{count}টি পাঠ",
  timelineNormal: "স্বাভাবিক (≤8°C)",
  timelineExcursion: "সীমা অতিক্রম (>8°C)",
  backToReadings: "পাঠে ফিরে যান",
  changeLanguage: "ভাষা পরিবর্তন করুন",
};
