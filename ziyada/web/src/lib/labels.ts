export function lotStateLabel(locale: string, state: string) {
  const ar: Record<string, string> = {
    SCHEDULED: "قريبًا",
    OPEN: "مباشر",
    CLOSING: "يغلق قريبًا",
    SOLD: "مباع",
    UNSOLD: "لم يُبع",
    AWARDED: "مُرسى",
    CASCADING: "عرض لاحق",
    PENDING_REVIEW: "بانتظار المراجعة",
    DRAFT: "مسودة",
    CANCELLED: "ملغى",
  };
  const en: Record<string, string> = {
    SCHEDULED: "Upcoming",
    OPEN: "Live",
    CLOSING: "Closing soon",
    SOLD: "Sold",
    UNSOLD: "Unsold",
    AWARDED: "Awarded",
    CASCADING: "Cascading",
    PENDING_REVIEW: "In review",
    DRAFT: "Draft",
    CANCELLED: "Cancelled",
  };
  return (locale === "en" ? en : ar)[state] || state;
}

export function statusLabel(locale: string, status: string) {
  const ar: Record<string, string> = {
    REGISTERED: "مسجّل",
    VERIFIED: "موثّق",
    QUALIFIED: "مؤهل للمزايدة",
    SUSPENDED: "موقوف",
    BLOCKED: "محظور",
    OFFERED: "معروض",
    ACCEPTED: "مقبول",
    DECLINED: "معتذر",
    LAPSED: "انتهت المهلة",
    PENDING: "قيد الانتظار",
    INITIATED: "بدأ",
    SUCCEEDED: "تم",
    FAILED: "فشل",
    DECLINED_CARD: "مرفوض",
    APPROVED: "موافق عليه",
    REJECTED: "مرفوض",
    EXPIRED: "انتهى الوقت",
    DONE: "تم",
    OPEN: "مفتوح",
    RESOLVED: "محلول",
    AVAILABLE: "متاح",
    HELD: "محجوز",
    LISTED: "معروض",
    SOLD: "مباع",
    SECURITY: "ضمان المزايدة",
    DEPOSIT: "عربون",
    BALANCE: "المتبقي",
    FINANCE: "التمويل",
    INSURANCE: "التأمين",
    PDI: "الفحص",
    REGISTRATION: "التسجيل",
    HANDOVER: "التسليم",
    COMPLETED: "مكتمل",
    REQUESTED: "مطلوب",
    DRAFT: "مسودة",
    PUBLISH: "نشر",
    CANCEL: "إلغاء",
    REVIEW: "مراجعة",
  };
  const en: Record<string, string> = {
    REGISTERED: "Registered",
    VERIFIED: "Verified",
    QUALIFIED: "Qualified to bid",
    SUSPENDED: "Suspended",
    BLOCKED: "Blocked",
    OFFERED: "Offered",
    ACCEPTED: "Accepted",
    DECLINED: "Declined",
    LAPSED: "Lapsed",
    PENDING: "Pending",
    INITIATED: "Started",
    SUCCEEDED: "Paid",
    FAILED: "Failed",
    APPROVED: "Approved",
    REJECTED: "Rejected",
    EXPIRED: "Timed out",
    DONE: "Done",
    OPEN: "Open",
    RESOLVED: "Resolved",
    AVAILABLE: "Available",
    HELD: "Held",
    LISTED: "Listed",
    SOLD: "Sold",
    SECURITY: "Bid security",
    DEPOSIT: "Deposit",
    BALANCE: "Balance",
    FINANCE: "Finance",
    INSURANCE: "Insurance",
    PDI: "Inspection",
    REGISTRATION: "Registration",
    HANDOVER: "Handover",
    COMPLETED: "Completed",
    REQUESTED: "Requested",
    DRAFT: "Draft",
    PUBLISH: "Publish",
    CANCEL: "Cancel",
    REVIEW: "Review",
  };
  return (locale === "en" ? en : ar)[status] || status;
}

export function specLabel(locale: string, value: string) {
  if (locale === "en") return value;
  const map: Record<string, string> = {
    Petrol: "بنزين",
    Diesel: "ديزل",
    Hybrid: "هجين",
    Electric: "كهرباء",
    Automatic: "أوتوماتيك",
    Manual: "عادي",
    Riyadh: "الرياض",
    "Demo Yard": "ساحة العرض",
  };
  return map[value] || value;
}

export function auditLabel(locale: string, action: string) {
  const ar: Record<string, string> = {
    "bidder.registered": "تسجيل مزايد",
    "bidder.verified": "توثيق مزايد",
    "bidder.suspend": "إيقاف مزايد",
    "lot.created": "إنشاء مزاد",
    "lot.publish_requested": "طلب نشر",
    "lot.priced": "تسعير مزاد",
    "approval.decided": "قرار اعتماد",
  };
  const en: Record<string, string> = {
    "bidder.registered": "Bidder registered",
    "bidder.verified": "Bidder verified",
    "bidder.suspend": "Bidder suspended",
    "lot.created": "Lot created",
    "lot.publish_requested": "Publish requested",
    "lot.priced": "Lot priced",
    "approval.decided": "Approval decided",
  };
  return (locale === "en" ? en : ar)[action] || action;
}

export function bidError(locale: string, code: string) {
  const ar: Record<string, string> = {
    NOT_QUALIFIED: "أكمل التوثيق وأضف ضمان المزايدة قبل المزايدة.",
    INSUFFICIENT_SECURITY: "ضمان المزايدة غير كافٍ لهذه السيارة.",
    LIMIT_EXCEEDED: "هذه المزايدة تتجاوز حد المزايدة.",
    LOT_TERMS_NOT_ACCEPTED: "اقبل شروط السيارة أولاً.",
    BELOW_INCREMENT: "المبلغ أقل من الحد الأدنى التالي.",
    BELOW_MINIMUM: "المبلغ أقل من الحد الأدنى لهذه السيارة.",
    AUDIENCE_MISMATCH: "هذه السيارة مخصّصة لحسابات الشركات.",
    CANNOT_OUTBID_SELF: "أنت في الصدارة. لا يمكنك المزايدة على عرضك.",
    LOT_NOT_OPEN: "المزايدة غير مفتوحة على هذه السيارة الآن.",
    LOT_CLOSED: "أُغلقت المزايدة على هذه السيارة.",
    INVALID_AMOUNT: "أدخل مبلغًا صحيحًا بالريال.",
    PROXY_NOT_RAISED: "ارفع الحد أو المبلغ المغلق فوق عرضك السابق.",
    BIDDER_SUSPENDED: "هذا الحساب موقوف عن المزايدة.",
    BIDDER_BLOCKED: "هذا الحساب محظور.",
    FINANCE_CAP_EXCEEDED: "المبلغ يتجاوز موافقة التمويل.",
    CONFIRM_LARGE_JUMP: "المبلغ أعلى بكثير من السعر الحالي. أكّد مرة أخرى.",
  };
  const en: Record<string, string> = {
    NOT_QUALIFIED: "Verify your identity and add bidding security first.",
    INSUFFICIENT_SECURITY: "Bidding security is not enough for this car.",
    LIMIT_EXCEEDED: "This bid is above your bidding limit.",
    LOT_TERMS_NOT_ACCEPTED: "Accept the car terms first.",
    BELOW_INCREMENT: "That amount is below the next minimum.",
    BELOW_MINIMUM: "That amount is below the minimum for this car.",
    AUDIENCE_MISMATCH: "This car is reserved for corporate accounts.",
    CANNOT_OUTBID_SELF: "You are already leading. You cannot bid against yourself.",
    LOT_NOT_OPEN: "Bidding is not open on this car right now.",
    LOT_CLOSED: "Bidding on this car has closed.",
    INVALID_AMOUNT: "Enter a whole riyal amount.",
    PROXY_NOT_RAISED: "Raise the sealed amount above your previous bid.",
    BIDDER_SUSPENDED: "This account is suspended from bidding.",
    BIDDER_BLOCKED: "This account is blocked.",
    FINANCE_CAP_EXCEEDED: "That amount is above the finance approval.",
    CONFIRM_LARGE_JUMP: "That jump is large. Confirm again.",
  };
  return (locale === "en" ? en : ar)[code] || code;
}
