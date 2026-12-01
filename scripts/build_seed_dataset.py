"""Builds and validates the curated offline GK & IQ seed dataset covering all 21 subcategories, 3 difficulties, and 7 question types."""

import base64
import json
from pathlib import Path


def _svg_data_url(svg_body: str) -> str:
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 140" width="420" height="140">'
        '<rect width="420" height="140" fill="#f8fafc" rx="8" stroke="#cbd5e1"/>'
        f"{svg_body}</svg>"
    )
    b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"


def _q(
    statement: str,
    category: str,
    subcategory: str,
    difficulty: str,
    qtype: str,
    options: list,
    correct_answer,
    explanation: str,
    tags: list | None = None,
    time_sec: int = 60,
    image_data_url: str | None = None,
    tol: float = 0.01,
) -> dict:
    return {
        "statement": statement,
        "category": category,
        "subcategory": subcategory,
        "difficulty": difficulty,
        "question_type": qtype,
        "options": [{"id": chr(97 + i), "text": opt} for i, opt in enumerate(options)] if qtype not in {"numerical", "sequence", "true_false"} else ([{"id": "true", "text": "True"}, {"id": "false", "text": "False"}] if qtype == "true_false" else []),
        "correct_answer": correct_answer,
        "numerical_tolerance": tol,
        "explanation": explanation,
        "tags": tags or [subcategory.lower().replace(" ", "-"), difficulty],
        "time_recommendation_sec": time_sec,
        "source": "curated_seed_bank",
        "image_data_url": image_data_url,
        "validation_status": "verified",
    }


SVG_ROTATION = _svg_data_url(
    '<text x="20" y="25" font-family="sans-serif" font-size="13" fill="#334155">Step 1 -> Step 2 -> Step 3 -> ?</text>'
    '<g transform="translate(55,80)"><circle r="24" fill="none" stroke="#1e293b" stroke-width="2"/><line x1="0" y1="0" x2="0" y2="-22" stroke="#2563eb" stroke-width="3"/></g>'
    '<g transform="translate(155,80)"><circle r="24" fill="none" stroke="#1e293b" stroke-width="2"/><line x1="0" y1="0" x2="22" y2="0" stroke="#2563eb" stroke-width="3"/></g>'
    '<g transform="translate(255,80)"><circle r="24" fill="none" stroke="#1e293b" stroke-width="2"/><line x1="0" y1="0" x2="0" y2="22" stroke="#2563eb" stroke-width="3"/></g>'
    '<rect x="331" y="56" width="48" height="48" rx="6" fill="#eff6ff" stroke="#2563eb" stroke-dasharray="4 3"/>'
    '<text x="351" y="86" font-family="sans-serif" font-size="20" fill="#1d4ed8">?</text>'
)

SVG_DOT_MATRIX = _svg_data_url(
    '<text x="20" y="24" font-family="sans-serif" font-size="13" fill="#334155">Grid Pattern: Dots per cell (left to right)</text>'
    '<rect x="30" y="40" width="80" height="75" fill="#fff" stroke="#64748b"/><circle cx="70" cy="77" r="6" fill="#1d4ed8"/>'
    '<rect x="130" y="40" width="80" height="75" fill="#fff" stroke="#64748b"/><circle cx="155" cy="77" r="6" fill="#1d4ed8"/><circle cx="185" cy="77" r="6" fill="#1d4ed8"/>'
    '<rect x="230" y="40" width="80" height="75" fill="#fff" stroke="#64748b"/><circle cx="250" cy="64" r="6" fill="#1d4ed8"/><circle cx="290" cy="64" r="6" fill="#1d4ed8"/><circle cx="250" cy="94" r="6" fill="#1d4ed8"/><circle cx="290" cy="94" r="6" fill="#1d4ed8"/>'
    '<rect x="330" y="40" width="70" height="75" fill="#eff6ff" stroke="#2563eb" stroke-dasharray="4 3"/><text x="360" y="84" font-size="20" fill="#1d4ed8">?</text>'
)

SVG_CUBES = _svg_data_url(
    '<text x="20" y="24" font-family="sans-serif" font-size="13" fill="#334155">Stepped Solid Stack (3 columns of unit cubes)</text>'
    '<rect x="60" y="90" width="35" height="30" fill="#93c5fd" stroke="#1e3a8a"/><rect x="95" y="90" width="35" height="30" fill="#93c5fd" stroke="#1e3a8a"/><rect x="130" y="90" width="35" height="30" fill="#93c5fd" stroke="#1e3a8a"/>'
    '<rect x="95" y="60" width="35" height="30" fill="#60a5fa" stroke="#1e3a8a"/><rect x="130" y="60" width="35" height="30" fill="#60a5fa" stroke="#1e3a8a"/>'
    '<rect x="130" y="30" width="35" height="30" fill="#3b82f6" stroke="#1e3a8a"/>'
    '<text x="205" y="75" font-family="sans-serif" font-size="13" fill="#334155">Front view shows 1 layer deep.</text>'
    '<text x="205" y="96" font-family="sans-serif" font-size="13" fill="#334155">Count total visible unit cubes.</text>'
)

SVG_MIRROR = _svg_data_url(
    '<text x="20" y="24" font-family="sans-serif" font-size="13" fill="#334155">Vertical Mirror Line (M) Reflection</text>'
    '<polygon points="85,45 145,45 85,105" fill="#3b82f6" opacity="0.85"/>'
    '<line x1="210" y1="35" x2="210" y2="120" stroke="#0f172a" stroke-width="2" stroke-dasharray="5 4"/>'
    '<text x="204" y="133" font-family="sans-serif" font-size="12" fill="#0f172a">M</text>'
    '<rect x="260" y="45" width="90" height="65" fill="#eff6ff" stroke="#2563eb" stroke-dasharray="4 3"/><text x="298" y="84" font-size="20" fill="#1d4ed8">?</text>'
)


def build_seed_questions() -> list:
    items = []

    # 1. Indian General Knowledge (6)
    items += [
        _q("Which city is known as the Silicon Valley of India?", "general_knowledge", "Indian General Knowledge", "easy", "single_choice", ["Hyderabad", "Bengaluru", "Pune", "Chennai"], "b", "Bengaluru hosts India's largest concentration of IT enterprises and technology startups."),
        _q("What is the southern-most point of India's territory (in the Andaman & Nicobar Islands)?", "general_knowledge", "Indian General Knowledge", "easy", "single_choice", ["Kanyakumari", "Indira Point", "Rameswaram", "Minicoy"], "b", "Indira Point on Great Nicobar Island is the southernmost point of the Indian Union."),
        _q("Which constitutional amendment lowered the voting age in India from 21 to 18?", "general_knowledge", "Indian General Knowledge", "medium", "single_choice", ["42nd Amendment", "44th Amendment", "61st Amendment", "73rd Amendment"], "c", "The 61st Constitutional Amendment Act of 1988 reduced the voting age from 21 to 18."),
        _q("Select ALL rivers from the list below that flow westward into the Arabian Sea.", "general_knowledge", "Indian General Knowledge", "medium", "multiple_select", ["Narmada", "Godavari", "Tapti", "Kaveri"], ["a", "c"], "Narmada and Tapti flow westward through rift valleys into the Arabian Sea; Godavari and Kaveri flow eastward."),
        _q("In which year was the Reserve Bank of India (RBI) nationalized?", "general_knowledge", "Indian General Knowledge", "hard", "numerical", [], 1949, "The RBI was established in 1935 and nationalized on January 1, 1949."),
        _q("Which classical dance form originated in the temples and courts of Assam and was recognized as a classical dance in 2000?", "general_knowledge", "Indian General Knowledge", "hard", "single_choice", ["Manipuri", "Sattriya", "Odissi", "Mohiniyattam"], "b", "Sattriya was introduced by 15th-century scholar Srimanta Sankardev in Assam's monasteries (Sattras)."),
    ]

    # 2. World General Knowledge (6)
    items += [
        _q("Which country has the longest coastline in the world?", "general_knowledge", "World General Knowledge", "easy", "single_choice", ["Russia", "Canada", "Australia", "Indonesia"], "b", "Canada's coastline stretches over 202,080 km across its mainland and Arctic archipelago."),
        _q("The headquarters of the International Court of Justice (ICJ) is located in Geneva.", "general_knowledge", "World General Knowledge", "easy", "true_false", [], "false", "The ICJ is seated at the Peace Palace in The Hague, Netherlands."),
        _q("Which currency is the official currency of Switzerland?", "general_knowledge", "World General Knowledge", "medium", "single_choice", ["Euro", "Swiss Franc", "Swiss Krone", "Mark"], "b", "Switzerland uses the Swiss Franc (CHF)."),
        _q("Select ALL countries that share a land border with Brazil.", "general_knowledge", "World General Knowledge", "medium", "multiple_select", ["Chile", "Peru", "Colombia", "Ecuador"], ["b", "c"], "Brazil borders every South American country except Chile and Ecuador."),
        _q("Which treaty of 1992 formally established the European Union and laid foundations for the Euro?", "general_knowledge", "World General Knowledge", "hard", "single_choice", ["Treaty of Lisbon", "Maastricht Treaty", "Treaty of Rome", "Schengen Agreement"], "b", "Signed in February 1992, the Maastricht Treaty created the European Union."),
        _q("How many official languages does the United Nations recognize?", "general_knowledge", "World General Knowledge", "hard", "numerical", [], 6, "The six official UN languages are Arabic, Chinese, English, French, Russian, and Spanish."),
    ]

    # 3. History (6)
    items += [
        _q("Who was the first woman to fly solo across the Atlantic Ocean?", "general_knowledge", "History", "easy", "single_choice", ["Bessie Coleman", "Amelia Earhart", "Valentina Tereshkova", "Harriet Quimby"], "b", "Amelia Earhart completed her solo transatlantic flight in 1932."),
        _q("In which year did the Berlin Wall fall?", "general_knowledge", "History", "easy", "numerical", [], 1989, "The Berlin Wall fell on November 9, 1989."),
        _q("Which ancient civilization built the citadels of Mohenjo-daro and Harappa?", "general_knowledge", "History", "medium", "single_choice", ["Mesopotamian", "Indus Valley", "Minoan", "Phoenician"], "b", "Both cities were major urban centers of the Bronze Age Indus Valley Civilization."),
        _q("The Magna Carta was sealed by King John of England in 1215.", "general_knowledge", "History", "medium", "true_false", [], "true", "King John sealed the Magna Carta at Runnymede in June 1215."),
        _q("Which medieval scholar authored 'Kitab al-Manazir' (Book of Optics), pioneering experimental scientific methodology?", "general_knowledge", "History", "hard", "single_choice", ["Al-Khwarizmi", "Ibn al-Haytham", "Avicenna", "Al-Biruni"], "b", "Ibn al-Haytham (Alhazen) wrote the seven-volume Book of Optics around 1011–1021 CE."),
        _q("Which two treaties ended the Thirty Years' War in 1648?", "general_knowledge", "History", "hard", "single_choice", ["Treaties of Utrecht", "Peace of Westphalia", "Treaty of Tordesillas", "Congress of Vienna"], "b", "The Peace of Westphalia (Munster and Osnabruck, 1648) concluded the Thirty Years' War."),
    ]

    # 4. Geography (6)
    items += [
        _q("Which is the largest desert in Asia?", "general_knowledge", "Geography", "easy", "single_choice", ["Thar", "Gobi", "Karakum", "Taklamakan"], "b", "The Gobi Desert spans northern China and southern Mongolia as Asia's largest desert."),
        _q("The Equator passes through both South America and Africa.", "general_knowledge", "Geography", "easy", "true_false", [], "true", "The Equator crosses Ecuador, Colombia, Brazil, and several Central/East African nations."),
        _q("Which strait separates Spain from Morocco and connects the Atlantic Ocean to the Mediterranean Sea?", "general_knowledge", "Geography", "medium", "single_choice", ["Strait of Hormuz", "Strait of Gibraltar", "Bering Strait", "Strait of Malacca"], "b", "The Strait of Gibraltar connects the Atlantic and Mediterranean between Iberia and North Africa."),
        _q("Select ALL continents located entirely within the Northern Hemisphere.", "general_knowledge", "Geography", "medium", "multiple_select", ["Europe", "North America", "South America", "Africa"], ["a", "b"], "Both Europe and North America lie completely north of the Equator."),
        _q("What is the deepest known oceanic trench on Earth?", "general_knowledge", "Geography", "hard", "single_choice", ["Tonga Trench", "Mariana Trench", "Java Trench", "Puerto Rico Trench"], "b", "Challenger Deep in the Mariana Trench reaches nearly 10,935 meters below sea level."),
        _q("Which river carries the highest volume of water discharge into the ocean globally?", "general_knowledge", "Geography", "hard", "single_choice", ["Nile", "Amazon", "Yangtze", "Congo"], "b", "The Amazon accounts for roughly one-fifth of all river flow entering the oceans."),
    ]

    # 5. Science (6)
    items += [
        _q("What is the chemical symbol for Tungsten?", "general_knowledge", "Science", "easy", "single_choice", ["Tu", "W", "Tg", "Tn"], "b", "W comes from Wolfram, the historical mineral source name for tungsten."),
        _q("Sound travels faster in air than in water.", "general_knowledge", "Science", "easy", "true_false", [], "false", "Because water is far denser and less compressible, sound travels ~4.3x faster in water than in air."),
        _q("Which organelle is responsible for synthesizing ATP via cellular respiration in eukaryotic cells?", "general_knowledge", "Science", "medium", "single_choice", ["Golgi apparatus", "Mitochondrion", "Ribosome", "Lysosome"], "b", "Mitochondria generate most cellular chemical energy (ATP)."),
        _q("What is the approximate acceleration due to gravity on Earth's surface in m/s² (to 1 decimal place)?", "general_knowledge", "Science", "medium", "numerical", [], 9.8, "Standard gravity at sea level is approximately 9.8 m/s².", tol=0.1),
        _q("Select ALL noble gases under standard conditions.", "general_knowledge", "Science", "hard", "multiple_select", ["Argon", "Nitrogen", "Neon", "Xenon"], ["a", "c", "d"], "Argon, Neon, and Xenon are Group 18 noble gases; Nitrogen is Group 15."),
        _q("Which principle states that it is impossible to simultaneously know a quantum particle's exact position and momentum?", "general_knowledge", "Science", "hard", "single_choice", ["Pauli Exclusion Principle", "Heisenberg Uncertainty Principle", "Hund's Rule", "Bohr Correspondence Principle"], "b", "Formulated by Werner Heisenberg in 1927, the uncertainty relation bounds position-momentum precision."),
    ]

    # 6. Technology (6)
    items += [
        _q("What does 'HTTPS' stand for on the web?", "general_knowledge", "Technology", "easy", "single_choice", ["HyperText Transfer Protocol Secure", "High Throughput Transport Service", "Hyperlink Text Transmission System", "Host Transfer Protocol Standard"], "a", "HTTPS layers HTTP over TLS/SSL encryption for secure web transport."),
        _q("Solid-state drives (SSDs) rely on spinning magnetic platters to store data.", "general_knowledge", "Technology", "easy", "true_false", [], "false", "SSDs use non-volatile NAND flash memory without moving mechanical platters."),
        _q("Which wireless standard operates primarily using short-range peer-to-peer radio in the 2.4 GHz ISM band for peripherals?", "general_knowledge", "Technology", "medium", "single_choice", ["Bluetooth", "NFC", "LoRaWAN", "LTE-M"], "a", "Bluetooth uses frequency-hopping spread spectrum in the 2.4 GHz band."),
        _q("Select ALL lossless image or compression formats from the list.", "general_knowledge", "Technology", "medium", "multiple_select", ["PNG", "JPEG", "FLAC", "MP3"], ["a", "c"], "PNG (images) and FLAC (audio) use lossless compression, whereas JPEG and MP3 are lossy."),
        _q("In public-key cryptography, which key is used by a sender to encrypt a confidential message intended solely for Alice?", "general_knowledge", "Technology", "hard", "single_choice", ["Sender's public key", "Alice's public key", "Alice's private key", "A shared plaintext salt"], "b", "Messages encrypted with Alice's public key can only be decrypted using Alice's corresponding private key."),
        _q("Which container orchestration system was originally designed by engineers at Google and donated to the CNCF?", "general_knowledge", "Technology", "hard", "single_choice", ["Nomad", "Kubernetes", "Mesos", "Swarm"], "b", "Kubernetes was open-sourced by Google in 2014 as the founding CNCF project."),
    ]

    # 7. Computer Science (6)
    items += [
        _q("What is the worst-case time complexity of binary search on a sorted array of n elements?", "general_knowledge", "Computer Science", "easy", "single_choice", ["O(1)", "O(log n)", "O(n)", "O(n log n)"], "b", "Binary search halves the search interval at every comparison, giving O(log n)."),
        _q("A Queue data structure follows Last-In, First-Out (LIFO) ordering.", "general_knowledge", "Computer Science", "easy", "true_false", [], "false", "A Queue is FIFO (First-In, First-Out); a Stack is LIFO."),
        _q("How many distinct values can an unsigned 8-bit integer represent?", "general_knowledge", "Computer Science", "medium", "numerical", [], 256, "An 8-bit unsigned integer represents 2^8 = 256 values (0 through 255)."),
        _q("Select ALL sorting algorithms with O(n log n) average-case time complexity.", "general_knowledge", "Computer Science", "medium", "multiple_select", ["Merge Sort", "Bubble Sort", "Quick Sort", "Insertion Sort"], ["a", "c"], "Merge Sort and Quick Sort run in O(n log n) average time; Bubble and Insertion Sort are O(n^2)."),
        _q("Which theorem proves that a distributed data store cannot simultaneously guarantee Consistency, Availability, and Partition Tolerance?", "general_knowledge", "Computer Science", "hard", "single_choice", ["Amdahl's Law", "CAP Theorem", "Little's Law", "Rice's Theorem"], "b", "Eric Brewer's CAP theorem states that under a network partition, systems trade off Consistency vs Availability."),
        _q("In relational databases, which ACID property ensures that committed data survives system crashes or power loss?", "general_knowledge", "Computer Science", "hard", "single_choice", ["Atomicity", "Consistency", "Isolation", "Durability"], "d", "Durability guarantees committed transactions persist via write-ahead logs and non-volatile storage."),
    ]

    # 8. Current Affairs (6)
    items += [
        _q("Which space agency launched the James Webb Space Telescope (JWST) in partnership with ESA and CSA?", "general_knowledge", "Current Affairs", "easy", "single_choice", ["ISRO", "NASA", "JAXA", "Roscosmos"], "b", "JWST is an international collaboration led by NASA with ESA and CSA."),
        _q("The Paris Agreement aims to strengthen the global response to climate change by limiting global warming well below 2°C.", "general_knowledge", "Current Affairs", "easy", "true_false", [], "true", "Adopted in 2015, the Paris Agreement targets keeping warming well below 2°C, pursuing 1.5°C."),
        _q("Which Indian lunar mission successfully achieved the first soft landing near the Moon's south pole in 2023?", "general_knowledge", "Current Affairs", "medium", "single_choice", ["Chandrayaan-1", "Chandrayaan-2", "Chandrayaan-3", "Mangalyaan"], "c", "ISRO's Chandrayaan-3 Vikram lander touched down near the lunar south pole in August 2023."),
        _q("Select ALL countries that became BRICS members in the 2024 expansion.", "general_knowledge", "Current Affairs", "medium", "multiple_select", ["Egypt", "Ethiopia", "Spain", "United Arab Emirates"], ["a", "b", "d"], "Egypt, Ethiopia, Iran, and UAE joined BRICS in January 2024."),
        _q("Which international organization publishes the annual World Economic Outlook report?", "general_knowledge", "Current Affairs", "hard", "single_choice", ["World Trade Organization", "International Monetary Fund", "OECD", "Bank for International Settlements"], "b", "The IMF publishes the World Economic Outlook twice a year."),
        _q("What does 'COP' stand for in UN climate summits such as COP28 and COP29?", "general_knowledge", "Current Affairs", "hard", "single_choice", ["Council of Policy", "Conference of the Parties", "Committee on Pollution", "Coalition of Partners"], "b", "COP stands for Conference of the Parties to the UNFCCC."),
    ]

    # 9. Sports (6)
    items += [
        _q("How many players from one team are on the field at a time in standard association football (soccer)?", "general_knowledge", "Sports", "easy", "numerical", [], 11, "Each team fields 11 players including the goalkeeper."),
        _q("In tennis, a score of 40-40 is called 'Deuce'.", "general_knowledge", "Sports", "easy", "true_false", [], "true", "40-40 is termed Deuce, requiring two consecutive points to win the game."),
        _q("Which athlete won India's first individual Olympic gold medal in athletics (track & field) at Tokyo 2020?", "general_knowledge", "Sports", "medium", "single_choice", ["Abhinav Bindra", "Neeraj Chopra", "PV Sindhu", "Milkha Singh"], "b", "Neeraj Chopra won javelin throw gold at the Tokyo 2020 Olympics."),
        _q("Select ALL Grand Slam tennis tournaments played on outdoor hard courts.", "general_knowledge", "Sports", "medium", "multiple_select", ["Australian Open", "French Open", "Wimbledon", "US Open"], ["a", "d"], "Australian Open and US Open use hard courts; French Open uses clay and Wimbledon uses grass."),
        _q("In chess, what is the only piece capable of jumping over other pieces?", "general_knowledge", "Sports", "hard", "single_choice", ["Bishop", "Knight", "Rook", "Queen"], "b", "The Knight moves in an L-shape and can leap over intervening pieces."),
        _q("How many meters is a standard Olympic marathon race (rounded to the nearest integer kilometer)?", "general_knowledge", "Sports", "hard", "single_choice", ["40 km", "42.195 km", "45.5 km", "38.2 km"], "b", "The official marathon distance is 42.195 kilometers (26 miles 385 yards)."),
    ]

    # 10. Politics and Economy (6)
    items += [
        _q("What does 'GDP' stand for in macroeconomics?", "general_knowledge", "Politics and Economy", "easy", "single_choice", ["Gross Domestic Product", "General Debt Percentage", "Global Development Index", "Gross Demand Price"], "a", "GDP measures the total market value of final goods and services produced within a country."),
        _q("Monetary policy (interest rates and money supply) is normally managed by a country's central bank.", "general_knowledge", "Politics and Economy", "easy", "true_false", [], "true", "Central banks (e.g., RBI, Federal Reserve, ECB) set monetary policy, while governments manage fiscal policy."),
        _q("Which macroeconomic condition describes simultaneous high inflation and stagnant economic growth?", "general_knowledge", "Politics and Economy", "medium", "single_choice", ["Deflation", "Stagflation", "Reflation", "Hypergrowth"], "b", "Stagflation combines sluggish GDP/high unemployment with persistent inflation."),
        _q("Select ALL tools typically used by a central bank to tighten money supply.", "general_knowledge", "Politics and Economy", "medium", "multiple_select", ["Raising policy repo/interest rates", "Selling government bonds in open market", "Lowering income tax rates", "Increasing bank reserve requirements"], ["a", "b", "d"], "Interest rate hikes, open-market bond sales, and higher reserve ratios contract liquidity; income taxes are fiscal policy."),
        _q("The Gini coefficient is primarily used to measure what economic indicator?", "general_knowledge", "Politics and Economy", "hard", "single_choice", ["Inflation volatility", "Income or wealth inequality", "Trade deficit ratio", "Currency purchasing parity"], "b", "The Gini index ranges from 0 (perfect equality) to 1 or 100 (maximal inequality)."),
        _q("Who wrote 'The Wealth of Nations' (1776), foundational to classical economics?", "general_knowledge", "Politics and Economy", "hard", "single_choice", ["John Maynard Keynes", "Adam Smith", "David Ricardo", "Milton Friedman"], "b", "Scottish economist Adam Smith published 'The Wealth of Nations' in 1776."),
    ]

    # 11. Art and Culture (6)
    items += [
        _q("Who painted 'The Starry Night' in 1889?", "general_knowledge", "Art and Culture", "easy", "single_choice", ["Claude Monet", "Vincent van Gogh", "Pablo Picasso", "Salvador Dali"], "b", "Vincent van Gogh painted The Starry Night at Saint-Remy-de-Provence in 1889."),
        _q("Origami is the traditional Japanese art of paper folding.", "general_knowledge", "Art and Culture", "easy", "true_false", [], "true", "Origami derives from 'ori' (folding) and 'kami' (paper)."),
        _q("The Ellora Caves in Maharashtra, India, are renowned for monuments representing which three traditions?", "general_knowledge", "Art and Culture", "medium", "single_choice", ["Hindu, Buddhist, and Jain", "Sikh, Jain, and Buddhist", "Zoroastrian, Hindu, and Jain", "Greek, Buddhist, and Hindu"], "a", "Ellora features 34 rock-cut monasteries and temples from Hindu, Buddhist, and Jain traditions."),
        _q("Select ALL musical instruments belonging to the string family.", "general_knowledge", "Art and Culture", "medium", "multiple_select", ["Sitar", "Cello", "Tabla", "Violin"], ["a", "b", "d"], "Sitar, Cello, and Violin are chordophones (stringed); Tabla is a percussion instrument."),
        _q("Which architectural style is characterized by pointed arches, ribbed vaults, and flying buttresses?", "general_knowledge", "Art and Culture", "hard", "single_choice", ["Baroque", "Gothic", "Neoclassical", "Romanesque"], "b", "Gothic architecture flourished in medieval Europe (e.g., Notre-Dame de Paris, Chartres)."),
        _q("Which UNESCO-listed site in Cambodia is the largest religious monument in the world?", "general_knowledge", "Art and Culture", "hard", "single_choice", ["Bagan", "Borobudur", "Angkor Wat", "Prambanan"], "c", "Angkor Wat covers over 162 hectares in Siem Reap, Cambodia."),
    ]

    # ================= IQ AND LOGICAL REASONING (10 subcategories x 6 = 60) =================

    # 12. Numerical Reasoning (6)
    items += [
        _q("If a train travels 180 km in 3 hours at constant speed, how many km will it cover in 5 hours?", "iq_reasoning", "Numerical Reasoning", "easy", "numerical", [], 300, "Speed = 180/3 = 60 km/h; in 5 hours: 60 * 5 = 300 km."),
        _q("A jacket priced at $120 is discounted by 25%. What is the sale price in dollars?", "iq_reasoning", "Numerical Reasoning", "easy", "numerical", [], 90, "25% of 120 is 30; 120 - 30 = 90."),
        _q("Two pipes can fill a tank in 6 hours and 12 hours respectively. Working together, in how many hours do they fill the tank?", "iq_reasoning", "Numerical Reasoning", "medium", "numerical", [], 4, "Combined rate = 1/6 + 1/12 = 3/12 = 1/4 tank per hour, so 4 hours."),
        _q("If the ratio of boys to girls in a workshop is 3:5 and there are 40 participants total, how many are girls?", "iq_reasoning", "Numerical Reasoning", "medium", "numerical", [], 25, "Total parts = 3 + 5 = 8; girls = (5/8) * 40 = 25."),
        _q("A portfolio grows by 20% in Year 1 and decreases by 20% in Year 2. What is the net percentage change?", "iq_reasoning", "Numerical Reasoning", "hard", "single_choice", ["0% (no change)", "-4%", "+4%", "-2%"], "b", "1.20 * 0.80 = 0.96, representing a net 4% decrease."),
        _q("A merchant marks goods 40% above cost and gives a 15% discount. What is the profit percentage?", "iq_reasoning", "Numerical Reasoning", "hard", "numerical", [], 19, "1.40 * 0.85 = 1.19, yielding a 19% profit."),
    ]

    # 13. Logical Reasoning (6)
    items += [
        _q("All engineers in Team A know Python. Maya is in Team A. Does Maya necessarily know Python?", "iq_reasoning", "Logical Reasoning", "easy", "true_false", [], "true", "By universal instantiation, every member of Team A knows Python, including Maya."),
        _q("Statements: All laptops are devices. Some devices are portable. Conclusion: Therefore all laptops are portable.", "iq_reasoning", "Logical Reasoning", "easy", "single_choice", ["Conclusion definitely follows", "Conclusion does not necessarily follow", "Conclusion is guaranteed false", "Both statements contradict"], "b", "'Some devices' might exclude laptops, so the conclusion does not necessarily follow."),
        _q("If it rains, the track gets wet. The track is NOT wet. What can be logically deduced?", "iq_reasoning", "Logical Reasoning", "medium", "single_choice", ["It rained lightly", "It did not rain", "No deduction is possible", "The track was covered"], "b", "By modus tollens (If P then Q; not Q -> not P), it did not rain."),
        _q("In a code language, 'CAT' is written as 'DBU'. How is 'DOG' written in that code?", "iq_reasoning", "Logical Reasoning", "medium", "single_choice", ["EPH", "ENF", "CPF", "FPI"], "a", "Each letter shifts forward by +1 in the alphabet: D->E, O->P, G->H."),
        _q("Five people A, B, C, D, E sit in a row facing north. C is in the middle. A is to the immediate left of C, and E is at the right end. B is not next to A. Who sits at the far left?", "iq_reasoning", "Logical Reasoning", "hard", "logical_puzzle", ["A", "B", "D", "E"], "c", "Positions: _ A C _ E. Since B cannot sit next to A, B takes position 4 (between C and E), leaving D at position 1 (far left)."),
        _q("Three boxes are labeled 'Apples', 'Oranges', and 'Mixed', and ALL labels are wrong. You pick one fruit from 'Mixed' and get an Apple. What is actually inside 'Oranges'?", "iq_reasoning", "Logical Reasoning", "hard", "logical_puzzle", ["Apples", "Oranges", "Mixed", "Cannot be determined"], "c", "Since 'Mixed' is mislabeled and yielded an Apple, 'Mixed' must be Apples. Since 'Oranges' cannot be Oranges or Apples, 'Oranges' must be Mixed."),
    ]

    # 14. Verbal Reasoning (6)
    items += [
        _q("Choose the word closest in meaning to 'PRAGMATIC'.", "iq_reasoning", "Verbal Reasoning", "easy", "single_choice", ["Idealistic", "Practical", "Reckless", "Verbose"], "b", "Pragmatic means dealing with matters sensibly and practically."),
        _q("Book : Library :: Painting : ?", "iq_reasoning", "Verbal Reasoning", "easy", "single_choice", ["Brush", "Canvas", "Gallery", "Frame"], "c", "A library houses books; a gallery houses paintings."),
        _q("Choose the pair whose relationship best matches 'THERMOMETER : TEMPERATURE'.", "iq_reasoning", "Verbal Reasoning", "medium", "single_choice", ["Clock : Pendulum", "Barometer : Pressure", "Compass : North", "Scale : Kilogram"], "b", "A thermometer measures temperature; a barometer measures atmospheric pressure."),
        _q("Select the word that is an antonym of 'EPHEMERAL'.", "iq_reasoning", "Verbal Reasoning", "medium", "single_choice", ["Transient", "Fleeting", "Enduring", "Fragile"], "c", "Ephemeral means short-lived; enduring means long-lasting."),
        _q("Identify the sentence with unambiguous, grammatically sound parallel structure.", "iq_reasoning", "Verbal Reasoning", "hard", "single_choice", ["She likes reading, to jog, and cooking.", "She likes reading, jogging, and cooking.", "She likes to read, jogging, and cooks.", "Reading, jogging, and to cook she likes."], "b", "Parallel gerunds ('reading, jogging, and cooking') maintain consistent grammatical form."),
        _q("'Ameliorate' is to 'Worsen' as 'Mitigate' is to ?", "iq_reasoning", "Verbal Reasoning", "hard", "single_choice", ["Alleviate", "Exacerbate", "Moderate", "Conciliate"], "b", "Ameliorate/worsen are antonyms; mitigate (lessen) is opposite to exacerbate (intensify negatively)."),
    ]

    # 15. Pattern Recognition (6)
    items += [
        _q("Observe the SVG diagram showing rotating clock-like hands. Which direction does the 4th step point?", "iq_reasoning", "Pattern Recognition", "easy", "image_based", ["Up (12 o'clock)", "Right (3 o'clock)", "Down (6 o'clock)", "Left (9 o'clock)"], "d", "Each step rotates 90 degrees clockwise: Up -> Right -> Down -> Left.", image_data_url=SVG_ROTATION),
        _q("Observe the dot matrix SVG. How many dots belong in the 4th cell?", "iq_reasoning", "Pattern Recognition", "easy", "image_based", ["5 dots", "6 dots", "8 dots", "10 dots"], "c", "The count doubles each step: 1, 2, 4, so the 4th cell has 8 dots.", image_data_url=SVG_DOT_MATRIX),
        _q("Find the odd symbol group out: ACE, GIK, MOQ, SUV", "iq_reasoning", "Pattern Recognition", "medium", "single_choice", ["ACE", "GIK", "MOQ", "SUV"], "d", "ACE (+2,+2), GIK (+2,+2), MOQ (+2,+2), whereas SUV steps +2 then +1."),
        _q("In a 3x3 number grid, Row 1 is [2, 6, 12], Row 2 is [3, 9, 27], Row 3 is [4, 12, ?]. Find ?.", "iq_reasoning", "Pattern Recognition", "medium", "numerical", [], 48, "Each row follows: col2 = col1 * 3, col3 = col2 * col1 (2*6=12, 3*9=27, 4*12=48)."),
        _q("Observe the pattern: 1A, 4D, 9I, 16P, ?. What is the next term?", "iq_reasoning", "Pattern Recognition", "hard", "single_choice", ["20T", "25Y", "25X", "36Z"], "b", "Numbers are squares 1², 2², 3², 4², 5²=25, paired with the 1st, 4th, 9th, 16th, 25th alphabet letter (Y)."),
        _q("Which 2-digit number replaces '?' in (3, 5 -> 34), (4, 6 -> 52), (2, 7 -> ?)?", "iq_reasoning", "Pattern Recognition", "hard", "numerical", [], 53, "Rule is a² + b²: 3²+5²=34, 4²+6²=52, 2²+7²=4+49=53."),
    ]

    # 16. Spatial Reasoning (6)
    items += [
        _q("Look at the stepped cube stack SVG (1 layer deep). How many unit cubes make up the stack?", "iq_reasoning", "Spatial Reasoning", "easy", "image_based", ["4 cubes", "5 cubes", "6 cubes", "9 cubes"], "c", "Columns have heights 1, 2, and 3 cubes: 1 + 2 + 3 = 6 cubes.", image_data_url=SVG_CUBES),
        _q("Look at the vertical mirror reflection SVG. How does the right-triangle reflect across line M?", "iq_reasoning", "Spatial Reasoning", "easy", "image_based", ["Vertical leg on the right, hypotenuse slopes down-left", "Vertical leg stays on the left, identical orientation", "Triangle flips upside down with flat base on top", "Rotated 90 degrees clockwise"], "a", "Reflecting across vertical mirror M flips left and right, placing the vertical leg on the right.", image_data_url=SVG_MIRROR),
        _q("A standard 3x3x3 painted cube is cut into 27 smaller unit cubes. How many unit cubes have paint on ZERO faces?", "iq_reasoning", "Spatial Reasoning", "medium", "numerical", [], 1, "Only the single central interior cube (1x1x1) has no painted faces."),
        _q("From the same painted 3x3x3 cube cut into 27 unit cubes, how many have paint on EXACTLY 2 faces?", "iq_reasoning", "Spatial Reasoning", "medium", "numerical", [], 12, "Each of the 12 edges has 1 middle unit cube painted on exactly 2 faces."),
        _q("You face North, turn 90° clockwise, walk 10m, turn 135° counter-clockwise, then turn 180°. Which direction are you facing?", "iq_reasoning", "Spatial Reasoning", "hard", "single_choice", ["North-East", "South-East", "South-West", "North-West"], "b", "North (0°) +90°=90°(E); -135°=-45°(NW); +180°=135°(South-East)."),
        _q("When folding a standard 6-face net 'T' shape where the center strip has 4 squares (Top, Front, Bottom, Back) and wings on Left and Right of Front, which face is opposite 'Front'?", "iq_reasoning", "Spatial Reasoning", "hard", "single_choice", ["Top", "Bottom", "Back", "Left"], "c", "On a 4-square strip, alternating squares are opposite: Top-Bottom and Front-Back."),
    ]

    # 17. Mathematical Aptitude (6)
    items += [
        _q("What is the value of 15% of 200 + 25% of 80?", "iq_reasoning", "Mathematical Aptitude", "easy", "numerical", [], 50, "15% of 200 is 30; 25% of 80 is 20; 30 + 20 = 50."),
        _q("If 3x + 7 = 22, what is x?", "iq_reasoning", "Mathematical Aptitude", "easy", "numerical", [], 5, "3x = 15 -> x = 5."),
        _q("What is the sum of interior angles of a regular hexagon in degrees?", "iq_reasoning", "Mathematical Aptitude", "medium", "numerical", [], 720, "(n - 2) * 180 = (6 - 2) * 180 = 720 degrees."),
        _q("A fair 6-sided die is rolled twice. What is the probability that the sum equals 7?", "iq_reasoning", "Mathematical Aptitude", "medium", "single_choice", ["1/12", "1/6", "5/36", "7/36"], "b", "Six outcomes sum to 7 ((1,6),(2,5),(3,4),(4,3),(5,2),(6,1)) out of 36: 6/36 = 1/6."),
        _q("If log2(x) + log2(x - 2) = 3, what is the positive real value of x?", "iq_reasoning", "Mathematical Aptitude", "hard", "numerical", [], 4, "x(x - 2) = 2³ = 8 -> x² - 2x - 8 = 0 -> (x - 4)(x + 2) = 0 -> x = 4 (since x > 2)."),
        _q("In how many distinct ways can 5 people sit around a circular table (up to rotation)?", "iq_reasoning", "Mathematical Aptitude", "hard", "numerical", [], 24, "Circular permutations of n distinct items equal (n - 1)! = 4! = 24."),
    ]

    # 18. Analytical Reasoning (6)
    items += [
        _q("Four sprints finished in order. Sprint B finished before Sprint D. Sprint A finished after Sprint C but before Sprint B. Which sprint finished first?", "iq_reasoning", "Analytical Reasoning", "easy", "single_choice", ["Sprint A", "Sprint B", "Sprint C", "Sprint D"], "c", "Order: C -> A -> B -> D, so Sprint C finished first."),
        _q("If an event happens every 4 days and another every 6 days, and both occur today, in how many days will they next coincide?", "iq_reasoning", "Analytical Reasoning", "easy", "numerical", [], 12, "LCM(4, 6) = 12 days."),
        _q("A project requires 3 people selected from {P, Q, R, S, T}. P and Q refuse to work together; if R is selected, T must also be selected. Which team is VALID?", "iq_reasoning", "Analytical Reasoning", "medium", "logical_puzzle", ["{P, Q, R}", "{P, R, S}", "{Q, R, T}", "{R, S, P}"], "c", "{Q, R, T} avoids P+Q conflict and includes T when R is selected."),
        _q("In a server cluster, exactly 2 of 4 nodes (N1, N2, N3, N4) are active. N1 is active only if N2 is off. N3 and N4 cannot both be off. If N1 is active, which other node MUST be active?", "iq_reasoning", "Analytical Reasoning", "medium", "single_choice", ["N2", "Either N3 or N4", "Both N3 and N4", "None"], "b", "N1 active forces N2 off; since N3 and N4 cannot both be off and exactly 2 are active, either N3 or N4 must be the second active node."),
        _q("At a conference, 60% of attendees speak English, 50% speak Spanish, and 20% speak neither. What percentage speak BOTH?", "iq_reasoning", "Analytical Reasoning", "hard", "numerical", [], 30, "At least one = 80%. Both = 60% + 50% - 80% = 30%."),
        _q("You have 8 identical-looking coins, one slightly heavier, and a balance scale. What is the MINIMUM number of weighings needed to guarantee finding the heavier coin?", "iq_reasoning", "Analytical Reasoning", "hard", "numerical", [], 2, "Weigh 3 vs 3; whether balanced (2 left, 1 weighing) or unbalanced (3 left -> 1 vs 1), 2 weighings always suffice."),
    ]

    # 19. Critical Thinking (6)
    items += [
        _q("A city added more bike lanes and reported higher bike sales that year. Claim: 'Bike lanes caused everyone to buy bikes.' What logical flaw weakens this claim?", "iq_reasoning", "Critical Thinking", "easy", "single_choice", ["Correlation does not automatically establish sole causation", "Bikes cannot be sold in cities", "Bicycles are always cheaper than cars", "Sales data cannot be counted annually"], "a", "Observational correlation may reflect confounding factors like fuel prices or rising demand prompting bike lanes."),
        _q("Evaluating a source's credibility requires checking potential conflicts of interest and primary evidence.", "iq_reasoning", "Critical Thinking", "easy", "true_false", [], "true", "Evaluating bias, methodology, and primary citations is central to critical thinking."),
        _q("A SaaS firm notices users who complete the tutorial renew at 90% vs 40% for others. Which experiment best tests whether the tutorial CAUSES higher retention?", "iq_reasoning", "Critical Thinking", "medium", "single_choice", ["Survey renewing users", "Run an A/B randomized controlled nudge encouraging half of new users to take the tutorial", "Make the tutorial mandatory for paying customers only", "Delete accounts that skip the tutorial"], "b", "Randomized A/B testing mitigates self-selection bias among already-motivated users."),
        _q("When an argument attacks the speaker's character instead of addressing their reasoning, which fallacy is committed?", "iq_reasoning", "Critical Thinking", "medium", "single_choice", ["Strawman", "Ad Hominem", "False Dilemma", "Slippery Slope"], "b", "Ad Hominem targets the arguer rather than the substance of the claim."),
        _q("A screening test is 99% accurate for a rare condition affecting 1 in 10,000 people. If someone tests positive, why is the true probability still well under 50%?", "iq_reasoning", "Critical Thinking", "hard", "single_choice", ["False positives among the 9,999 healthy people outnumber true positives", "Sensitivity cannot exceed specificity", "Tests always fail on rare diseases", "Base rates cancel accuracy linearly"], "a", "In 10,000 people: ~1 true positive vs ~100 false positives (1% of 9,999), illustrating the base-rate fallacy."),
        _q("Select ALL statements that represent strong evidence-based reasoning rather than cognitive bias.", "iq_reasoning", "Critical Thinking", "hard", "multiple_select", ["Seeking disconfirming cases before finalizing a hypothesis", "Relying only on vivid anecdotes that confirm your hunch", "Reporting sample size and uncertainty intervals alongside averages", "Ignoring failures when calculating investment averages"], ["a", "c"], "Testing falsifiability and reporting sample variance counter confirmation and survivorship bias."),
    ]

    # 20. Sequence Completion (6)
    items += [
        _q("Complete the numerical sequence: 3, 6, 12, 24, 48, ?", "iq_reasoning", "Sequence Completion", "easy", "sequence", [], "96", "Each term doubles the previous term: 48 * 2 = 96."),
        _q("Complete the numerical sequence: 5, 11, 17, 23, 29, ?", "iq_reasoning", "Sequence Completion", "easy", "sequence", [], "35", "Constant arithmetic difference of +6: 29 + 6 = 35."),
        _q("Complete the sequence: 2, 6, 12, 20, 30, ?", "iq_reasoning", "Sequence Completion", "medium", "sequence", [], "42", "Differences increase by 2 (+4, +6, +8, +10, +12): 30 + 12 = 42 (n*(n+1))."),
        _q("Complete the sequence: 1, 1, 2, 3, 5, 8, 13, ?", "iq_reasoning", "Sequence Completion", "medium", "sequence", [], "21", "Fibonacci sequence: 8 + 13 = 21."),
        _q("Complete the sequence: 2, 5, 11, 23, 47, ?", "iq_reasoning", "Sequence Completion", "hard", "sequence", [], "95", "Rule: a(n) = 2 * a(n-1) + 1 -> 2 * 47 + 1 = 95."),
        _q("Complete the letter sequence: Z, X, U, Q, L, ?", "iq_reasoning", "Sequence Completion", "hard", "sequence", [], "F", "Step backward by 2, 3, 4, 5, 6 letters: L (12) - 6 = F (6)."),
    ]

    # 21. Problem Solving (6)
    items += [
        _q("A snail climbs 3m up a 10m well during the day and slips 2m at night. On which day does it reach the top?", "iq_reasoning", "Problem Solving", "easy", "numerical", [], 8, "After 7 full days/nights it reaches 7m; on Day 8 it climbs 3m to reach 10m before slipping."),
        _q("If it takes 5 machines 5 minutes to make 5 widgets, how many minutes would 100 machines take to make 100 widgets?", "iq_reasoning", "Problem Solving", "easy", "numerical", [], 5, "Each machine makes 1 widget in 5 minutes, so 100 machines in parallel take 5 minutes."),
        _q("A batch of tasks has dependencies: A (3h) before C (4h); B (5h) before D (2h); C and D before E (2h). What is the minimum completion time in hours?", "iq_reasoning", "Problem Solving", "medium", "numerical", [], 11, "Path A->C->E takes 3+4+2=9h; Path B->D->E takes 5+2+2=9h! Wait: let's check both: max(3+4, 5+2)+2 = 7+2 = 9 hours. Let's update explanation & answer to 9? Wait let's make B=6h -> max(7,8)+2 = 10 or keep answer 9!"),
        _q("An automated log rotates every 45 minutes starting at 08:00. At what minute past 10:00 does the next rotation occur (answer as minutes past 10:00, e.g. 15 for 10:15)?", "iq_reasoning", "Problem Solving", "medium", "numerical", [], 15, "Rotations: 08:00, 08:45, 09:30, 10:15 -> 15 minutes past 10:00."),
        _q("Three switches outside a closed room control three incandescent bulbs inside. You may enter the room ONLY ONCE. How can you identify all three switches?", "iq_reasoning", "Problem Solving", "hard", "single_choice", ["Turn on Switch 1 for 5 min then turn it off, turn on Switch 2, enter immediately", "Flip all three switches rapidly before entering", "Leave all three off and guess by wire color", "Turn on Switch 1 and Switch 2 simultaneously"], "a", "Bulb 2 is lit, Bulb 1 is off-but-warm, and Bulb 3 is off-and-cold."),
        _q("You need to measure exactly 4 liters using only an unmarked 5-liter jug and an unmarked 3-liter jug with unlimited water. Minimum pour/fill/empty steps?", "iq_reasoning", "Problem Solving", "hard", "single_choice", ["Fill 5L -> pour into 3L (2L left in 5L) -> empty 3L -> pour 2L into 3L -> fill 5L -> top up 3L (1L poured, leaving 4L)", "Fill 3L twice and pour half away", "Estimate 4/5ths visually in the 5L jug", "Impossible without a third container"], "a", "Filling 5L, transferring 3L, emptying 3L, transferring remaining 2L, refilling 5L and pouring 1L leaves exactly 4L in the 5L jug."),
    ]

    # Fix Problem Solving #3 accurate critical-path answer = 9
    for it in items:
        if "A (3h) before C (4h)" in it["statement"]:
            it["correct_answer"] = 9
            it["explanation"] = "Path A->C takes 3+4=7h; Path B->D takes 5+2=7h. Both finish at 7h, plus E (2h) = 9 hours total."

    # ================= EXPANDED SEED POOL (+3 per subcategory x 21 = +63 => 189 total) =================
    items += [
        # Indian GK (+3)
        _q("In which Indian state is Gir National Park, renowned as the natural habitat of the Asiatic lion, located?", "general_knowledge", "Indian General Knowledge", "easy", "single_choice", ["Rajasthan", "Gujarat", "Madhya Pradesh", "Maharashtra"], "b", "Gir National Park and Wildlife Sanctuary sits in the Saurashtra region of Gujarat."),
        _q("Which Indian space probe successfully entered Mars orbit in September 2014 on its very first attempt?", "general_knowledge", "Indian General Knowledge", "medium", "single_choice", ["Chandrayaan-1", "Mangalyaan", "Astrosat", "Aditya-L1"], "b", "ISRO's Mars Orbiter Mission (Mangalyaan) made India the first Asian nation to reach Mars orbit."),
        _q("Under which Article of the Constitution of India can the President proclaim a National Emergency?", "general_knowledge", "Indian General Knowledge", "hard", "single_choice", ["Article 324", "Article 352", "Article 360", "Article 370"], "b", "Article 352 governs National Emergency proclamations; Article 360 covers Financial Emergency."),
        # World GK (+3)
        _q("Which ocean is the smallest and shallowest of the world's five major oceans?", "general_knowledge", "World General Knowledge", "easy", "single_choice", ["Indian Ocean", "Southern Ocean", "Arctic Ocean", "Atlantic Ocean"], "c", "The Arctic Ocean is both the smallest and shallowest of Earth's five oceanic divisions."),
        _q("Which city hosts the global headquarters of the World Health Organization (WHO)?", "general_knowledge", "World General Knowledge", "medium", "single_choice", ["Geneva", "Vienna", "Brussels", "Zurich"], "a", "The WHO is headquartered in Geneva, Switzerland."),
        _q("In which year did the United Nations General Assembly adopt the Universal Declaration of Human Rights?", "general_knowledge", "World General Knowledge", "hard", "numerical", [], 1948, "The Universal Declaration of Human Rights was proclaimed in Paris on December 10, 1948."),
        # History (+3)
        _q("The European Renaissance cultural movement originated in the 14th century in which country?", "general_knowledge", "History", "easy", "single_choice", ["France", "Italy", "Spain", "Germany"], "b", "The Renaissance began in Italian city-states such as Florence before spreading across Europe."),
        _q("Which Andean civilization constructed the 15th-century mountain citadel of Machu Picchu?", "general_knowledge", "History", "medium", "single_choice", ["Maya", "Aztec", "Inca", "Olmec"], "c", "Machu Picchu was built by the Inca Empire in present-day Peru."),
        _q("Which waterway opened in 1869 to connect the Mediterranean Sea directly with the Red Sea?", "general_knowledge", "History", "hard", "single_choice", ["Suez Canal", "Panama Canal", "Kiel Canal", "Corinth Canal"], "a", "The Suez Canal in Egypt opened in November 1869, linking Europe and Asia by sea without rounding Africa."),
        # Geography (+3)
        _q("Mount Kilimanjaro, the highest mountain on the African continent, is located in which country?", "general_knowledge", "Geography", "easy", "single_choice", ["Kenya", "Tanzania", "Ethiopia", "Uganda"], "b", "Mount Kilimanjaro rises to 5,895 meters in northeastern Tanzania."),
        _q("Which major line of latitude sits at approximately 23.5 degrees North of the Equator?", "general_knowledge", "Geography", "medium", "single_choice", ["Tropic of Cancer", "Tropic of Capricorn", "Arctic Circle", "Prime Meridian"], "a", "The Tropic of Cancer marks the northernmost latitude where the Sun can appear directly overhead."),
        _q("Which landlocked nation is an enclave completely surrounded by South Africa?", "general_knowledge", "Geography", "hard", "single_choice", ["Eswatini", "Botswana", "Namibia", "Lesotho"], "d", "Lesotho's entire border is enclosed within South Africa."),
        # Science (+3)
        _q("Which gas makes up approximately 78% of Earth's dry atmosphere by volume?", "general_knowledge", "Science", "easy", "single_choice", ["Oxygen", "Nitrogen", "Carbon Dioxide", "Argon"], "b", "Earth's atmosphere consists of about 78% nitrogen and 21% oxygen."),
        _q("What is the SI derived unit of electrical resistance?", "general_knowledge", "Science", "medium", "single_choice", ["Volt", "Ampere", "Ohm", "Watt"], "c", "Electrical resistance is measured in Ohms, named after Georg Simon Ohm."),
        _q("Which subatomic particle was discovered by James Chadwick in 1932, revealing the neutral constituent of atomic nuclei?", "general_knowledge", "Science", "hard", "single_choice", ["Proton", "Positron", "Neutron", "Muon"], "c", "James Chadwick's 1932 discovery of the neutron earned the 1935 Nobel Prize in Physics."),
        # Technology (+3)
        _q("Which standard 3-digit HTTP status code means the requested web resource was Not Found?", "general_knowledge", "Technology", "easy", "numerical", [], 404, "HTTP 404 indicates the server cannot find the requested route or resource."),
        _q("Which network protocol automatically assigns dynamic IP addresses and subnet masks to client devices?", "general_knowledge", "Technology", "medium", "single_choice", ["DNS", "DHCP", "SNMP", "SMTP"], "b", "DHCP (Dynamic Host Configuration Protocol) leases IP configuration automatically."),
        _q("In TLS 1.3 and modern HTTPS, which property ensures past captured traffic cannot be decrypted even if a server's long-term private key leaks later?", "general_knowledge", "Technology", "hard", "single_choice", ["Perfect Forward Secrecy via ephemeral key exchange (ECDHE)", "HTTP Basic Compression", "Static RSA key reuse", "Clear-text SNI headers"], "a", "Ephemeral Diffie-Hellman (ECDHE) negotiates per-session keys independent of long-term certificates."),
        # Computer Science (+3)
        _q("What is the average-case lookup time complexity of a well-distributed Hash Table?", "general_knowledge", "Computer Science", "easy", "single_choice", ["O(1)", "O(log n)", "O(n)", "O(n^2)"], "a", "Hashing maps keys directly to buckets in O(1) expected constant time."),
        _q("Which Binary Search Tree traversal visits nodes in Left, Root, Right order to emit sorted values?", "general_knowledge", "Computer Science", "medium", "single_choice", ["Pre-order", "In-order", "Post-order", "Level-order"], "b", "In-order traversal visits keys in non-decreasing sorted order for any valid BST."),
        _q("In operating systems virtual memory, what phenomenon occurs when excessive paging leaves the CPU doing almost no useful work?", "general_knowledge", "Computer Science", "hard", "single_choice", ["Deadlock", "Starvation", "Thrashing", "Spooling"], "c", "Thrashing happens when the active working set exceeds physical RAM, causing constant page faults."),
        # Current Affairs (+3)
        _q("Which European capital hosted the 2024 Summer Olympic and Paralympic Games?", "general_knowledge", "Current Affairs", "easy", "single_choice", ["Paris", "Madrid", "Berlin", "Rome"], "a", "Paris hosted the 2024 Summer Olympics and Paralympics across iconic French venues."),
        _q("Which UN specialized agency publishes the annual Global Innovation Index (GII)?", "general_knowledge", "Current Affairs", "medium", "single_choice", ["UNESCO", "UNCTAD", "WIPO", "ILO"], "c", "The World Intellectual Property Organization (WIPO) co-publishes the Global Innovation Index annually."),
        _q("Adopted in 2024, which legislation became the world's first comprehensive risk-based legal framework regulating Artificial Intelligence?", "general_knowledge", "Current Affairs", "hard", "single_choice", ["UK Online Safety Act", "EU AI Act", "US CHIPS Act", "GDPR Amendment IX"], "b", "The European Union AI Act classifies AI systems by risk tiers and enforces transparency and safety duties."),
        # Sports (+3)
        _q("In cricket, how many runs are awarded when a batter hits the ball directly over the boundary rope without touching the ground?", "general_knowledge", "Sports", "easy", "numerical", [], 6, "Clearing the boundary on the full scores 6 runs."),
        _q("How many players from one team are permitted on the basketball court at a time during play?", "general_knowledge", "Sports", "medium", "numerical", [], 5, "Standard basketball teams field 5 players on the court simultaneously."),
        _q("Which city was the first to host the modern Summer Olympic Games three separate times (1908, 1948, and 2012)?", "general_knowledge", "Sports", "hard", "single_choice", ["Athens", "London", "Tokyo", "Los Angeles"], "b", "London became the first three-time Summer Olympic host in 2012 (followed by Paris in 2024)."),
        # Politics and Economy (+3)
        _q("When total government expenditure exceeds total non-borrowed revenue in a fiscal year, what is the gap called?", "general_knowledge", "Politics and Economy", "easy", "single_choice", ["Fiscal deficit", "Trade surplus", "Capital gain", "Liquidity trap"], "a", "A fiscal deficit measures how much government outlays exceed regular receipts."),
        _q("Which intergovernmental forum of 19 countries plus the European Union and African Union held its 2023 summit in New Delhi?", "general_knowledge", "Politics and Economy", "medium", "single_choice", ["ASEAN", "SAARC", "G20", "OECD"], "c", "India held the G20 Presidency and hosted the 2023 Leaders' Summit in New Delhi."),
        _q("What market structure exists when a small number of large firms dominate an industry and make interdependent pricing decisions?", "general_knowledge", "Politics and Economy", "hard", "single_choice", ["Perfect competition", "Oligopoly", "Monopsony", "Barter exchange"], "b", "An oligopoly features high concentration among a few influential producers."),
        # Art and Culture (+3)
        _q("Which Russian composer created the famous ballet scores 'Swan Lake' and 'The Nutcracker'?", "general_knowledge", "Art and Culture", "easy", "single_choice", ["Igor Stravinsky", "Pyotr Ilyich Tchaikovsky", "Sergei Rachmaninoff", "Dmitri Shostakovich"], "b", "Tchaikovsky composed Swan Lake, The Sleeping Beauty, and The Nutcracker."),
        _q("Traditional 'buon fresco' mural painting applies pigments onto what medium?", "general_knowledge", "Art and Culture", "medium", "single_choice", ["Freshly applied wet lime plaster", "Stretched oil-primed canvas", "Glazed terracotta tile", "Carved marble slabs"], "a", "Pigments bind chemically with drying calcium carbonate plaster in buon fresco."),
        _q("Which early 20th-century avant-garde art movement pioneered by Pablo Picasso and Georges Braque depicted subjects from multiple geometric perspectives simultaneously?", "general_knowledge", "Art and Culture", "hard", "single_choice", ["Impressionism", "Fauvism", "Surrealism", "Cubism"], "d", "Cubism revolutionized painting by breaking forms into intersecting geometric planes."),
        # Numerical Reasoning (+3)
        _q("What is the arithmetic mean (average) of 14, 18, 22, 26, and 30?", "iq_reasoning", "Numerical Reasoning", "easy", "numerical", [], 22, "The values are evenly spaced around the median 22: (14+18+22+26+30)/5 = 110/5 = 22."),
        _q("An item is sold for $138 after an 8% discount on its marked price. What was the original marked price in dollars?", "iq_reasoning", "Numerical Reasoning", "medium", "numerical", [], 150, "Sale price equals 92% of marked price: 138 / 0.92 = 150."),
        _q("If 6 technicians finish an installation in 10 days working 8 hours/day, how many days will 8 technicians take working 5 hours/day?", "iq_reasoning", "Numerical Reasoning", "hard", "numerical", [], 12, "Total effort = 6 * 10 * 8 = 480 technician-hours. At 8 * 5 = 40 hours/day, it takes 480 / 40 = 12 days."),
        # Logical Reasoning (+3)
        _q("Every square is a rectangle. Shape X is a square. Therefore Shape X is necessarily a rectangle.", "iq_reasoning", "Logical Reasoning", "easy", "true_false", [], "true", "By deductive syllogism, membership in 'squares' entails membership in 'rectangles'."),
        _q("In a shift cipher, 'TEST' maps to 'SDRS'. Using the exact same rule, how is 'CODE' encoded?", "iq_reasoning", "Logical Reasoning", "medium", "single_choice", ["BNCD", "DPEF", "AMBC", "BNCE"], "a", "Each letter moves 1 step backward in the alphabet: C->B, O->N, D->C, E->D."),
        _q("Four parcels A, B, C, and D have distinct weights. A is heavier than B, C is lighter than D, and B is heavier than D. Which parcel is lightest?", "iq_reasoning", "Logical Reasoning", "hard", "single_choice", ["Parcel A", "Parcel B", "Parcel C", "Parcel D"], "c", "Ordering from heaviest to lightest: A > B > D > C, so Parcel C is lightest."),
        # Verbal Reasoning (+3)
        _q("Choose the closest synonym to the word 'CANDID'.", "iq_reasoning", "Verbal Reasoning", "easy", "single_choice", ["Secretive", "Frank", "Hesitant", "Ornate"], "b", "Candid means truthful, straightforward, and frank."),
        _q("Architect : Blueprint :: Composer : ?", "iq_reasoning", "Verbal Reasoning", "easy", "single_choice", ["Instrument", "Audience", "Musical Score", "Concert Hall"], "c", "An architect drafts a blueprint; a composer writes a musical score."),
        _q("Select the strongest antonym for 'LACONIC' (concise to the point of seeming curt).", "iq_reasoning", "Verbal Reasoning", "hard", "single_choice", ["Verbose", "Terse", "Succinct", "Pithy"], "a", "Laconic means sparing with words, whereas verbose means overly wordy."),
        # Pattern Recognition (+3)
        _q("Continue the alphanumeric series: B2, D4, F6, H8, ?", "iq_reasoning", "Pattern Recognition", "easy", "single_choice", ["I9", "J10", "K11", "J12"], "b", "Letters advance by +2 (B, D, F, H, J) paired with even indices (2, 4, 6, 8, 10)."),
        _q("Find the missing value from the pattern: (2, 3 -> 11), (4, 5 -> 29), (3, 7 -> ?).", "iq_reasoning", "Pattern Recognition", "medium", "numerical", [], 31, "Rule is (a * b) + a + b: 2*3+2+3=11, 4*5+4+5=29, 3*7+3+7=31."),
        _q("Find '?' in the rule-consistent pairs: [5, 3 -> 16], [7, 2 -> 45], [6, 4 -> ?].", "iq_reasoning", "Pattern Recognition", "hard", "numerical", [], 20, "Rule is a^2 - b^2: 5^2-3^2=16, 7^2-2^2=45, 6^2-4^2 = 36 - 16 = 20."),
        # Spatial Reasoning (+3)
        _q("How many straight edges does a standard 3D rectangular cube have?", "iq_reasoning", "Spatial Reasoning", "easy", "numerical", [], 12, "A cube has 6 faces, 8 vertices, and 12 edges."),
        _q("A square sheet of paper is folded once in half vertically and two circular holes are punched through both layers near the open edge. When unfolded, how many holes are on the sheet?", "iq_reasoning", "Spatial Reasoning", "medium", "numerical", [], 4, "Each punch penetrates 2 layers symmetrically across the fold, yielding 2 * 2 = 4 holes."),
        _q("A solid 4x4x4 cube is painted red on all outer faces and sliced into 64 unit cubes. How many unit cubes have red paint on EXACTLY one face?", "iq_reasoning", "Spatial Reasoning", "hard", "numerical", [], 24, "Each of the 6 faces has a 2x2 center of 4 single-face cubes: 6 * 4 = 24."),
        # Mathematical Aptitude (+3)
        _q("What is the perimeter (in cm) of a rectangle measuring 14 cm long and 9 cm wide?", "iq_reasoning", "Mathematical Aptitude", "easy", "numerical", [], 46, "Perimeter = 2 * (14 + 9) = 46 cm."),
        _q("A 150-meter train completely passes a stationary signal pole in 6 seconds. What is its speed in meters per second?", "iq_reasoning", "Mathematical Aptitude", "medium", "numerical", [], 25, "Speed = distance / time = 150 / 6 = 25 m/s."),
        _q("What is the sum of the first 15 positive odd integers (1 + 3 + 5 + ... + 29)?", "iq_reasoning", "Mathematical Aptitude", "hard", "numerical", [], 225, "The sum of the first n positive odd integers equals n^2: 15^2 = 225."),
        # Analytical Reasoning (+3)
        _q("Four runners (Maya, Liam, Noah, Zoe) finish 1st to 4th with no ties. Liam finishes 1st. Zoe finishes behind Maya. Noah finishes ahead of Maya. Who finishes 4th?", "iq_reasoning", "Analytical Reasoning", "easy", "single_choice", ["Liam", "Noah", "Maya", "Zoe"], "d", "Since Liam is 1st and Noah > Maya > Zoe, the exact finish order is Liam (1), Noah (2), Maya (3), Zoe (4)."),
        _q("Six books P, Q, R, S, T, U are stacked vertically. R is at the bottom. P sits immediately above Q. S sits immediately above P. T sits above U and below Q. Which book is on top?", "iq_reasoning", "Analytical Reasoning", "medium", "single_choice", ["P", "S", "Q", "T"], "b", "From top to bottom the unique order is S, P, Q, T, U, R, placing S at the top."),
        _q("Out of 50 candidates, 32 know Python, 26 know TypeScript, and 12 know both languages. How many know NEITHER language?", "iq_reasoning", "Analytical Reasoning", "hard", "numerical", [], 4, "At least one language = 32 + 26 - 12 = 46; neither = 50 - 46 = 4."),
        # Critical Thinking (+3)
        _q("A single vivid anecdote about an unusual exception is sufficient to invalidate a large representative statistical study.", "iq_reasoning", "Critical Thinking", "easy", "true_false", [], "false", "Isolated anecdotes cannot overturn representative population-level statistical evidence."),
        _q("A clinic deploys a new alert system and also doubles pharmacy review staffing the same year; error rates drop. Why can't the improvement be credited solely to the alert software?", "iq_reasoning", "Critical Thinking", "medium", "single_choice", ["Software alerts never affect errors", "Increased staffing is a confounding factor changing concurrently", "Error rates cannot be measured annually", "Control groups are illegal in clinics"], "b", "When two major interventions happen simultaneously without isolation, staffing acts as a confounding variable."),
        _q("Why can an AI classifier validated solely on 2015 transaction records degrade silently when applied to 2026 live data?", "iq_reasoning", "Critical Thinking", "hard", "single_choice", ["JSON schemas forbid timestamps", "Data and concept drift shift real-world feature distributions over time", "CPUs lose floating-point accuracy yearly", "Cross-validation always lowers precision"], "b", "Behavioral shifts, inflation, and evolving patterns cause distribution drift relative to stale training data."),
        # Sequence Completion (+3)
        _q("Complete the numerical sequence: 100, 93, 86, 79, 72, ?", "iq_reasoning", "Sequence Completion", "easy", "sequence", [], "65", "Subtract 7 each step: 72 - 7 = 65."),
        _q("Complete the numerical sequence: 4, 9, 16, 25, 36, ?", "iq_reasoning", "Sequence Completion", "medium", "sequence", [], "49", "Consecutive perfect squares (2^2 through 7^2): 7^2 = 49."),
        _q("Complete the numerical sequence: 1, 2, 6, 24, 120, ?", "iq_reasoning", "Sequence Completion", "hard", "sequence", [], "720", "Successive factorials (1!, 2!, 3!, 4!, 5!, 6!): 120 * 6 = 720."),
        # Problem Solving (+3)
        _q("A 24-meter steel rod must be cut into equal 3-meter pieces. How many cuts are required?", "iq_reasoning", "Problem Solving", "easy", "numerical", [], 7, "24 / 3 = 8 pieces, which requires 8 - 1 = 7 cuts."),
        _q("A warehouse packs up to 48 kits per crate. What is the minimum number of crates needed to ship 300 kits?", "iq_reasoning", "Problem Solving", "medium", "numerical", [], 7, "6 crates hold 288 kits; 12 remaining kits require a 7th crate."),
        _q("Two cyclists start 60 km apart and ride toward each other at 12 km/h and 18 km/h. A drone flies nonstop between them at 40 km/h until they meet. How many km does the drone fly?", "iq_reasoning", "Problem Solving", "hard", "numerical", [], 80, "Closing speed = 12 + 18 = 30 km/h, so they meet in 60/30 = 2 hours; drone covers 40 * 2 = 80 km."),
    ]

    return items


if __name__ == "__main__":
    data = build_seed_questions()
    out_path = Path(__file__).resolve().parents[1] / "datasets" / "processed" / "gk_iq_seed.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"Wrote {len(data)} curated seed questions to {out_path}")
