"""Baseline question bank: the Cyber Resilience Explainer content.

Each question is written for a trustee or manager with no technical background:
the plain question to ask, why it matters, what a good answer sounds like, and
what should worry you.
"""

# Each question maps to an area of the NCSC's supplier assurance questions, so
# a charity can see the plain-English bank lines up with government guidance.
NCSC_SUPPLIER_QUESTIONS_URL = "https://www.ncsc.gov.uk/guidance/supplier-assurance-questions"

EVIDENCE_KINDS = [
    ("cyber_essentials", "Cyber Essentials"),
    ("cyber_essentials_plus", "Cyber Essentials Plus"),
    ("iso27001", "ISO 27001"),
    ("soc2", "SOC 2 report"),
    ("backup_test", "Backup restore test"),
    ("pen_test", "Penetration test summary"),
    ("insurance", "Cyber / PI insurance"),
    ("dpa", "Data processing agreement"),
]

# key: stable id for syncing the bank into existing databases; never change it
BASELINE_QUESTIONS = [
    {
        "topic": "Backups",
        "key": "backups-restore",
        "ncsc": "Incidents and recovery",
        "text": "When did you last test restoring our data from a backup, and what happened?",
        "why": "Backups that have never been restored often fail at the moment you need them, such as after ransomware, an accidental deletion or a stolen laptop. Taking backups is only half the job.",
        "good": "A restore was tested in the last three months, with a written result. At least one copy is kept separately or offline so ransomware can't reach it. They can tell you how long a full restore would take.",
        "red": "\"We back up every night\" with no mention of testing. Only one copy. Backups sit on the same network as your live data. Nobody knows how long a restore would take.",
    },
    {
        "topic": "Accreditation",
        "key": "accreditation",
        "ncsc": "Contract and certifications",
        "text": "Do you hold Cyber Essentials or Cyber Essentials Plus, and does it cover the services you provide to us?",
        "why": "Cyber Essentials is the UK government-backed baseline for basic security controls. It is quick to check and many funders and contracts now expect it.",
        "good": "A current certificate whose scope includes the systems that hold your data. You can check the certificate on the IASME register.",
        "red": "The certificate has expired, covers only the supplier's head office, or they have been \"working towards it\" for more than a year.",
    },
    {
        "topic": "Updates",
        "key": "updates",
        "ncsc": "Protecting their network",
        "text": "How quickly do you install security updates on our laptops, servers and network equipment?",
        "why": "Most attacks use weaknesses that already have a fix. Unsupported software never gets fixed at all.",
        "good": "Critical and high-risk updates are installed within 14 days (the Cyber Essentials standard), mostly automatically, and they can show you a report. Nothing out of support is still in use.",
        "red": "\"When we get round to it.\" Updates are left to staff. Software that is out of support (for example Windows 10 since October 2025) is still running.",
    },
    {
        "topic": "Access",
        "key": "mfa",
        "ncsc": "Protecting their network",
        "text": "Is multi-factor authentication (MFA) switched on for all our email and admin accounts?",
        "why": "Stolen or guessed passwords are the most common way into a charity's email. MFA, a code or app prompt on top of the password, stops most of these attacks.",
        "good": "Yes, for every user and every admin account, including the supplier's own accounts that manage your systems.",
        "red": "Only some accounts. Admin accounts are exempt \"for convenience\". Shared logins.",
    },
    {
        "topic": "Access",
        "key": "supplier-access",
        "ncsc": "Protecting their network",
        "text": "Who at your company can access our systems, and how is that access removed when they leave?",
        "why": "Your IT provider usually holds the keys to everything. You should know who has them.",
        "good": "Named individuals with their own accounts, protected by MFA and logged. Access is removed the day someone leaves, and they can tell you how they check.",
        "red": "A shared engineer login. No list of who has access. Former staff could still log in.",
    },
    {
        "topic": "Access",
        "key": "leavers",
        "ncsc": None,
        "text": "What happens to accounts when one of our staff or volunteers leaves?",
        "why": "Accounts left open after people leave are an easy way in, and a data protection risk.",
        "good": "A simple leaver process: accounts are disabled the same day you ask, files are handed over, and accounts are reviewed regularly (for example every quarter).",
        "red": "Accounts stay open until someone notices. No regular review.",
    },
    {
        "topic": "Incidents",
        "key": "incident-response",
        "ncsc": "Incidents and recovery",
        "text": "If we are hacked or hit by ransomware, what will you do, how quickly, and what will it cost us?",
        "why": "The first hours matter. You don't want to be negotiating response times and charges in the middle of a crisis.",
        "good": "A written incident plan, an out-of-hours contact, response times in the contract, clear charges, and they know you may need to report to the ICO within 72 hours.",
        "red": "No plan. \"Call us and we'll see.\" Incident work charged at an unknown hourly rate.",
    },
    {
        "topic": "Data",
        "key": "data-location",
        "ncsc": "Offshoring and personal data",
        "text": "Where is our data stored, and which other companies can access it?",
        "why": "Under UK GDPR, your charity is responsible for personal data even when a supplier holds it.",
        "good": "Stored in the UK or another country with adequate protection. A list of subcontractors (sub-processors). A data processing agreement in your contract.",
        "red": "They don't know, won't say, or there is no data processing agreement.",
    },
    {
        "topic": "Supply chain",
        "key": "supply-chain",
        "ncsc": "Contract and certifications",
        "text": "Which other companies do you rely on to deliver our service, and how do you check their security?",
        "why": "Many attacks come through a supplier's supplier, such as remote-management tools or cloud hosting. Your risk includes theirs.",
        "good": "They can name their key providers and explain how they check them, for example by requiring Cyber Essentials or ISO 27001.",
        "red": "They have no visibility of their own suppliers.",
    },
    {
        "topic": "Exit",
        "key": "exit",
        "ncsc": "Contract and certifications",
        "text": "If we leave you, how do we get our data, passwords and admin access back?",
        "why": "Some charities find their supplier owns their Microsoft 365 or Google admin account, or their domain name, which makes leaving very hard.",
        "good": "A documented handover. Your charity owns the admin accounts and the domain name, and the supplier is just given access to them.",
        "red": "The supplier registered your domain or admin account in its own name. Handover is not covered in the contract.",
    },
    {
        "topic": "Monitoring",
        "key": "monitoring",
        "ncsc": "Protecting their network",
        "text": "How would you know if someone was attacking our systems right now?",
        "why": "Antivirus alone isn't enough. Someone needs to be watching for warning signs and acting on them.",
        "good": "Security software is monitored centrally, alerts are reviewed by a person, and they can give a recent example of something they caught.",
        "red": "\"Antivirus is installed.\" Nobody reviews the alerts.",
    },
    {
        "topic": "Insurance",
        "key": "insurance",
        "ncsc": None,
        "text": "Do you have professional indemnity and cyber insurance that would cover a mistake of yours affecting us?",
        "why": "If a supplier's error causes a breach, you need to know they can pay to put it right.",
        "good": "Current professional indemnity and cyber insurance, with cover levels they will share.",
        "red": "No insurance, or they won't tell you.",
    },
    {
        "key": "breaches",
        "ncsc": "Incidents and recovery",
        "topic": "Incidents",
        "text": "Have you had any security breaches in the last three years that we should know about, and what did you change afterwards?",
        "why": "A supplier that has had an incident isn't automatically a bad choice, but one that hides it is. How they handled it, and what they changed, tells you a lot.",
        "good": "An honest answer: either none, or a short account of what happened, how quickly affected customers were told, and what changed as a result.",
        "red": "Evasive answers or \"we can't discuss that\". Finding out about a breach from someone else.",
    },
    {
        "key": "devices",
        "ncsc": "Protecting data",
        "topic": "Devices",
        "text": "Are our laptops and phones encrypted, and how do you wipe or destroy old devices and disks?",
        "why": "Lost and stolen laptops are one of the most common ways charities lose personal data. Old devices sold or recycled without being wiped can leak years of records.",
        "good": "Encryption (such as BitLocker or FileVault) is switched on and checked on every device they manage. Lost devices can be wiped remotely. Old disks are wiped or destroyed, with a certificate to prove it.",
        "red": "Only some devices are encrypted. No remote wipe. Old laptops are passed on or recycled with no record of wiping.",
    },
    # Post-quantum readiness (8 Dec 2026). Claims checked against the NCSC's PQC migration
    # timelines, "Next steps in preparing for post-quantum cryptography" and the 3 Dec 2026 blog on
    # cryptographic agility; sources in docs/decisions.md. Small organisations mostly get PQC through
    # their suppliers, so these are questions to ask, not jobs for the charity.
    {
        "key": "crypto-where",
        "ncsc": "Protecting data",
        "topic": "Encryption",
        "text": "Do you know where encryption protects our data in the services you run for us, and could you change it if you had to?",
        "why": "Encryption keeps your data private online and in storage. The NCSC asks organisations to find out where they use it, so it can be updated as advice changes. For a small charity, most of it sits with your suppliers.",
        "good": "They can name the services that hold or carry your data, such as email, shared files, your client records and your website, and say how each one is protected. They keep a record of this, or are building one. They can move to newer methods through normal updates, without disrupting your work.",
        "red": "\"Everything is encrypted\" with no detail. \"It's all handled by Microsoft\" with nothing about which services or settings. No record of where encryption is used. Changing it would mean replacing whole systems.",
    },
    {
        "key": "crypto-pqc-plan",
        "ncsc": "Contract and certifications",
        "topic": "Encryption",
        "text": "What is your plan for post-quantum encryption, and when will the services you run for us move to it?",
        "why": "Post-quantum encryption is designed to stay secure against future quantum computers. The NCSC asks organisations to plan the move by 2028, protect their most important systems by 2031 and finish by 2035. Small organisations should get it through their suppliers' updates.",
        "good": "A plan with dates that fit the NCSC's timeline. They know what the big providers they rely on have said, and which connections already use post-quantum methods: web browsers already do. Changes will arrive as normal updates, with nothing for you to do except check they've happened.",
        "red": "No plan, or \"it isn't an issue yet\". No dates. They don't know what the providers they rely on are doing. A plan that depends on you buying a replacement system without saying when.",
    },
    {
        "key": "crypto-keys",
        "ncsc": "Protecting data",
        "topic": "Encryption",
        "text": "Who looks after the certificates and keys that protect our services, and how quickly could they be replaced?",
        "why": "Certificates and keys prove that a website or service is genuine. The NCSC says services can't do that in a quantum-safe way until their certificates are replaced, so being able to swap them quickly matters.",
        "good": "A named person or team looks after them. There is a list of every certificate and its renewal date, renewals happen automatically, and nothing has expired by surprise. A certificate or key can be replaced in hours or days, not months.",
        "red": "Nobody owns this. A certificate has expired before and taken a website or email offline. Keys are sent by email or kept in a spreadsheet. Replacing one would need a project.",
    },
]
