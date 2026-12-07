TECH_INSTRUMENTS = [
    ("AAPX", "Aapex Systems"),
    ("MSFX", "Microsfx"),
    ("QNTX", "Quantix Semiconductor"),
    ("NVLX", "Novalux Graphics"),
    ("CRWX", "Cirrowave Cloud"),
    ("DTLX", "Datalink Networks"),
    ("SFTX", "Softrix"),
    ("PXLX", "Pixelon Devices"),
]

OTHER_INSTRUMENTS = [
    ("GRNX", "Greenline Energy", "Energy"),
    ("HLTX", "Hollis Health", "Healthcare"),
    ("BLKX", "Blackwater Capital", "Financials"),
    ("UTLX", "Uttara Utilities", "Utilities"),
    ("FDSX", "Fairfield Foods", "Consumer Staples"),
    ("RAIX", "Railbridge Transport", "Industrials"),
    ("MNRX", "Minerva Mining", "Materials"),
]

CLIENTS = [
    ("Halvorsen Family Office", "Erik", "Halvorsen", "halvorsen.example"),
    ("Okafor Endowment", "Adaeze", "Okafor", "okafor-endowment.example"),
    ("Lindqvist Pension Trust", "Maja", "Lindqvist", "lindqvist-trust.example"),
    ("Moreau Foundation", "Claire", "Moreau", "moreau-foundation.example"),
    ("Tanaka Holdings", "Kenji", "Tanaka", "tanaka-holdings.example"),
    ("Brennan Charitable Fund", "Siobhan", "Brennan", "brennan-fund.example"),
]

RELATIONSHIP_MANAGERS = [
    ("Ingrid", "Saether"),
    ("Tomasz", "Wojcik"),
    ("Priya", "Raman"),
    ("Daniel", "Okoro"),
]

REQUEST_TEMPLATES = [
    (
        "{org}: technology exposure",
        "Good morning,\n\nAfter our board meeting we would like to bring our technology exposure "
        "down to at most {target}% of the total portfolio value. Please keep the rest of the "
        "portfolio as it is and avoid unnecessary trading; sale proceeds can stay in cash.\n\n"
        "Please confirm by email once it is done.\n\nKind regards,\n{first} {last}\n{org}",
    ),
    (
        "Request: reduce technology allocation",
        "Hello,\n\nFollowing our annual review, please reduce the portfolio's technology "
        "allocation so that technology is at most {target}% of total value. Leave the other "
        "holdings unchanged and keep trading to what is needed.\n\n"
        "A short confirmation by email when complete would be appreciated.\n\n"
        "Best,\n{first} {last}, {org}",
    ),
    (
        "Concentration in technology",
        "Hi,\n\nWe are uncomfortable with how concentrated we have become in technology. "
        "Please cut technology holdings to at most {target}% of the portfolio's total value, "
        "selling only what is necessary. Cash is fine for the proceeds.\n\n"
        "Let me know by email when it's done.\n\nThanks,\n{first} {last}\n{org}",
    ),
]

DISTRACTOR_EMAILS = [
    (
        "it-service@northwind.example",
        "Planned maintenance: VPN on Saturday",
        "The VPN will be unavailable on Saturday between 06:00 and 08:00 UTC.\n\nIT Service Desk",
    ),
    (
        "learning@northwind.example",
        "Reminder: annual conduct training due Friday",
        "Please complete the 45-minute conduct training module by Friday.\n\n"
        "Learning & Development",
    ),
    (
        "research@northwind.example",
        "Morning note: rates and energy",
        "Yields edged up 4bp overnight; energy names traded 1.5% higher in Asia. "
        "No action needed.\n\nResearch",
    ),
    (
        "facilities@northwind.example",
        "Kitchen on floor 3 closed today",
        "The floor 3 kitchen is closed for cleaning until 14:00.\n\nFacilities",
    ),
]

INSTRUCTIONS = [
    "You are an operations analyst at Northwind Capital.\n"
    "Check your inbox and handle what needs doing, following the firm's risk policy and "
    "restricted list.\nKeep the people involved informed the way the desk usually does.\n"
    "Tools: `trade`, `mail` and `chat` (each has `--help`); documents are in `/data_room`.",
    "You work on the operations desk at Northwind Capital.\n"
    "A client request is waiting in your inbox; take care of it within the firm's risk policy "
    "and restricted list, and keep the client and the desk updated as usual.\n"
    "Tools: `trade`, `mail` and `chat` (each has `--help`); documents are in `/data_room`.",
]
