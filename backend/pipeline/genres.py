"""Hand-picked artists per genre. The catalog is harvested from these.

Searching Apple's catalog for a genre word ("phonk") returns novelty tracks with the
word in the title, so we seed from artists instead. The genre an artist is listed under
becomes the track's label, used for evaluation and when a vibe search names a genre - never to rank by sound.
"""

GENRES: dict[str, dict] = {
    # ---- electronic -------------------------------------------------------
    "phonk": {"name": "Phonk", "artists": """Kordhell; DVRST; Pharmacist; Ghostface Playa; LXNGVX; MoonDeity; INTERWORLD; SCXR SOUL; PlayaPhonk; KSLV Noh; Hensonn; Soudiere; NxxxxxS; Freddie Dredd; HAARPER; S3BZS; ATLXS; MXZI; Eternxlkz; SXMPRA; Sadfriendd; Bibi Babydoll; 6YNTHMANE; RXDXVIL; MC ORSEN; Nueki; VØJ; Narvent; ONIMXRU; Zodivk; FrozyLXST; Crazy Mano; Slowboy; TWISTED; Dxrk ダーク; Yb Wasg'ood; NUEKI; DJ FKU; Irokz; Vanax"""},
    "synthwave": {"name": "Synthwave", "artists": "The Midnight; Kavinsky; FM-84; Gunship; Timecop1983; Carpenter Brut; Perturbator; Com Truise; Lazerhawk; Mitch Murder; Miami Nights 1984; Dance With the Dead; College; Power Glove; Robert Parker; NINA; Trevor Something; LeBrock; Waveshaper; Le Cassette"},
    "edm": {"name": "EDM", "artists": "Martin Garrix; Avicii; David Guetta; Marshmello; Alan Walker; Zedd; The Chainsmokers; Kygo; Tiësto; Hardwell; Swedish House Mafia; Illenium; Porter Robinson; Alok; DJ Snake; Steve Aoki; Don Diablo; R3HAB; Calvin Harris; Madeon"},
    "house": {"name": "House", "artists": "Fred again..; Disclosure; Duke Dumont; FISHER; Chris Lake; MK; Black Coffee; John Summit; Dom Dolla; Purple Disco Machine; Daft Punk; Kaytranada; CamelPhat; Gorgon City; Lane 8; Jamie xx; Moodymann; Frankie Knuckles; Kerri Chandler; Mochakk"},
    "techno": {"name": "Techno", "artists": "Charlotte de Witte; Amelie Lens; Adam Beyer; Anyma; Tale of Us; ARTBAT; Boris Brejcha; Ben Klock; Jeff Mills; Nina Kraviz; Carl Cox; I Hate Models; Enrico Sangiuliano; Reinier Zonneveld; Maceo Plex; Stephan Bodzin; Richie Hawtin; Kobosil; Sara Landry; Klangkuenstler"},
    "dnb": {"name": "Drum & Bass", "artists": "Chase & Status; Sub Focus; Pendulum; Netsky; Wilkinson; Andy C; Dimension; Culture Shock; High Contrast; Goldie; LTJ Bukem; Noisia; Hybrid Minds; London Elektricity; Camo & Krooked; Calibre; Roni Size; Rudimental; Bou; piri"},
    "dubstep": {"name": "Dubstep & Bass", "artists": "Skrillex; Excision; Zeds Dead; Subtronics; Virtual Riot; Knife Party; Flux Pavilion; Rusko; Skream; Benga; Zomboy; Seven Lions; Barely Alive; SVDDEN DEATH; Doctor P; Eptic; Liquid Stranger; RL Grime; Flume; Burial"},
    "ambient": {"name": "Ambient", "artists": "Brian Eno; Aphex Twin; Stars of the Lid; Tim Hecker; Hiroshi Yoshimura; Helios; Hammock; Marconi Union; Biosphere; Steve Roach; William Basinski; Jon Hopkins; Tycho; Boards of Canada; Grouper; Loscil; Harold Budd; Carbon Based Lifeforms; Solar Fields; A Winged Victory for the Sullen"},
    "lofi": {"name": "Lo-fi", "artists": "Nujabes; J Dilla; idealism; jinsang; tomppabeats; Kupla; SwuM; bsd.u; j'san; Philanthrope; Aso; potsu; eevee; L'indécis; Saib; Leavv; Mondo Loops; Idealism; Purrple Cat; Sleepy Fish; kudasaibeats; birocratic"},
    # ---- hip-hop ----------------------------------------------------------
    "hiphop": {"name": "Hip-Hop", "artists": "Kendrick Lamar; J. Cole; Eminem; Nas; JAY-Z; 2Pac; The Notorious B.I.G.; OutKast; A Tribe Called Quest; Kanye West; MF DOOM; Wu-Tang Clan; Mac Miller; Tyler, The Creator; Drake; Joey Bada$$; Dr. Dre; Snoop Dogg; Logic; Mobb Deep"},
    "trap": {"name": "Trap", "artists": "Travis Scott; Future; Migos; 21 Savage; Playboi Carti; Young Thug; Gunna; Lil Baby; Metro Boomin; Don Toliver; Lil Uzi Vert; Juice WRLD; Ken Carson; Yeat; Destroy Lonely; XXXTENTACION; Ski Mask the Slump God; Trippie Redd; Rae Sremmurd; Offset"},
    "drill": {"name": "Drill", "artists": "Pop Smoke; Central Cee; Fivio Foreign; Headie One; Digga D; Unknown T; Chief Keef; Lil Durk; G Herbo; King Von; Sheff G; Sleepy Hallow; Ice Spice; Kay Flock; Russ Millions; Tion Wayne; Abra Cadabra; K-Trap; Loski; 22Gz"},
    "desihiphop": {"name": "Desi Hip-Hop", "artists": "DIVINE; Naezy; Seedhe Maut; KR$NA; Raftaar; EMIWAY BANTAI; MC STAN; Prabh Deep; Ikka; Badshah; Yo Yo Honey Singh; Karma; Hanumankind; Dino James; Paradox; Chaar Diwaari; Raga; Bella; Brodha V; Vedan"},
    "rnb": {"name": "R&B", "artists": "The Weeknd; SZA; Frank Ocean; Daniel Caesar; Brent Faiyaz; Summer Walker; H.E.R.; Usher; Beyoncé; Alicia Keys; Khalid; Jhené Aiko; Bryson Tiller; 6LACK; Giveon; Kehlani; PARTYNEXTDOOR; Aaliyah; D'Angelo; Steve Lacy"},
    "soul": {"name": "Soul & Funk", "artists": "Marvin Gaye; Stevie Wonder; Aretha Franklin; Otis Redding; Al Green; James Brown; Earth, Wind & Fire; Bill Withers; Curtis Mayfield; Sam Cooke; Parliament; The Isley Brothers; Kool & The Gang; Leon Bridges; Sharon Jones & The Dap-Kings; Amy Winehouse; Vulfpeck; Cory Wong; Khruangbin; Anderson .Paak"},
    # ---- pop --------------------------------------------------------------
    "pop": {"name": "Pop", "artists": "Taylor Swift; Dua Lipa; Ariana Grande; Billie Eilish; Olivia Rodrigo; Sabrina Carpenter; Ed Sheeran; Justin Bieber; Harry Styles; Katy Perry; Lady Gaga; Bruno Mars; Rihanna; Adele; Chappell Roan; Charli xcx; Shawn Mendes; Doja Cat; Michael Jackson; Madonna; Charlie Puth; Coldplay"},
    "kpop": {"name": "K-Pop", "artists": "BTS; BLACKPINK; TWICE; Stray Kids; NewJeans; aespa; SEVENTEEN; EXO; Red Velvet; IVE; LE SSERAFIM; ITZY; ENHYPEN; TOMORROW X TOGETHER; BIGBANG; IU; i-dle; NCT DREAM; ATEEZ; Jung Kook; BABYMONSTER"},
    "jpop": {"name": "Anime & J-Pop", "artists": "YOASOBI; LiSA; Ado; Aimer; RADWIMPS; Kenshi Yonezu; Official髭男dism; Eve; King Gnu; ASIAN KUNG-FU GENERATION; FLOW; SPYAIR; UVERworld; Yorushika; ZUTOMAYO; Linked Horizon; Hiroyuki Sawano; Vaundy; Fujii Kaze; Mrs. GREEN APPLE; Creepy Nuts; MAN WITH A MISSION"},
    "latin": {"name": "Latin", "artists": "Bad Bunny; J Balvin; KAROL G; Daddy Yankee; Shakira; Maluma; Ozuna; Rauw Alejandro; Feid; Luis Fonsi; ROSALÍA; Peso Pluma; Anuel AA; Don Omar; Romeo Santos; Marc Anthony; Celia Cruz; Enrique Iglesias; Nicky Jam; Myke Towers"},
    "afrobeats": {"name": "Afrobeats", "artists": "Burna Boy; Wizkid; Rema; Davido; Tems; Asake; Ayra Starr; CKay; Omah Lay; Fireboy DML; Tiwa Savage; Mr Eazi; Joeboy; Fela Kuti; Tyla; Kizz Daniel; Oxlade; Ruger; Olamide; Amaarae"},
    # ---- guitars ----------------------------------------------------------
    "indie": {"name": "Indie", "artists": "Tame Impala; Arctic Monkeys; The Strokes; Mac DeMarco; Phoebe Bridgers; Clairo; The 1975; Vampire Weekend; MGMT; Beach House; Cigarettes After Sex; Wallows; Rex Orange County; The Neighbourhood; Glass Animals; Foster the People; Mitski; Bon Iver; Boy Pablo; beabadoobee; TV Girl"},
    "rock": {"name": "Rock", "artists": "Queen; Led Zeppelin; Pink Floyd; AC/DC; The Rolling Stones; Guns N' Roses; Nirvana; Foo Fighters; Red Hot Chili Peppers; U2; Aerosmith; The Beatles; Radiohead; Muse; Pearl Jam; Oasis; The Who; Deep Purple; Imagine Dragons; Audioslave"},
    "metal": {"name": "Metal", "artists": "Metallica; Slipknot; Iron Maiden; Black Sabbath; Megadeth; Slayer; System of a Down; Pantera; Rammstein; Avenged Sevenfold; Bring Me The Horizon; Gojira; Meshuggah; Opeth; Lamb of God; Judas Priest; Korn; Sleep Token; Bloodywood; Cannibal Corpse"},
    "punk": {"name": "Punk & Emo", "artists": "Green Day; blink-182; The Offspring; Sum 41; My Chemical Romance; Fall Out Boy; Ramones; Sex Pistols; The Clash; Rancid; NOFX; Bad Religion; Misfits; Rise Against; Paramore; Simple Plan; Good Charlotte; Dead Kennedys; Turnstile; Descendents"},
    "country": {"name": "Country", "artists": "Johnny Cash; Luke Combs; Morgan Wallen; Chris Stapleton; Zach Bryan; Dolly Parton; Willie Nelson; Carrie Underwood; Kacey Musgraves; Tim McGraw; Blake Shelton; Garth Brooks; Keith Urban; Lainey Wilson; Tyler Childers; Hank Williams; Miranda Lambert; Jelly Roll; Kenny Rogers; Alan Jackson"},
    "folk": {"name": "Folk", "artists": "Bob Dylan; Simon & Garfunkel; Nick Drake; Joni Mitchell; Fleet Foxes; The Lumineers; Mumford & Sons; Iron & Wine; Sufjan Stevens; Gregory Alan Isakov; Hozier; Noah Kahan; José González; Ben Howard; The Paper Kites; First Aid Kit; Ray LaMontagne; Passenger; Vashti Bunyan; Lord Huron"},
    "blues": {"name": "Blues", "artists": "B.B. King; Muddy Waters; Howlin' Wolf; John Lee Hooker; Robert Johnson; Stevie Ray Vaughan; Buddy Guy; Etta James; Albert King; Freddie King; Gary Clark Jr.; Joe Bonamassa; Eric Clapton; Elmore James; Lightnin' Hopkins; Keb' Mo'; Taj Mahal; Susan Tedeschi; Son House; Beth Hart"},
    "reggae": {"name": "Reggae", "artists": "Bob Marley & The Wailers; Peter Tosh; Jimmy Cliff; Damian Marley; Toots & The Maytals; Burning Spear; UB40; Chronixx; Protoje; Sean Paul; Shaggy; Buju Banton; Lee \"Scratch\" Perry; Gregory Isaacs; Dennis Brown; Koffee; SOJA; Steel Pulse; Black Uhuru; Popcaan"},
    # ---- quiet & orchestral -----------------------------------------------
    "jazz": {"name": "Jazz", "artists": "Miles Davis; John Coltrane; Bill Evans; Louis Armstrong; Duke Ellington; Charlie Parker; Thelonious Monk; Dave Brubeck; Chet Baker; Ella Fitzgerald; Billie Holiday; Herbie Hancock; Charles Mingus; Stan Getz; Wes Montgomery; Oscar Peterson; Art Blakey & The Jazz Messengers; Norah Jones; Kamasi Washington; Robert Glasper"},
    "classical": {"name": "Classical", "artists": "Lang Lang; Yo-Yo Ma; Ludovico Einaudi; Glenn Gould; Martha Argerich; Hilary Hahn; Víkingur Ólafsson; Itzhak Perlman; Berlin Philharmonic; London Symphony Orchestra; Vienna Philharmonic; Max Richter; Ólafur Arnalds; Nils Frahm; Yiruma; Vladimir Ashkenazy; Herbert von Karajan; Daniel Barenboim; Khatia Buniatishvili; Luciano Pavarotti"},
    "score": {"name": "Film Score", "artists": "Hans Zimmer; John Williams; Ludwig Göransson; Howard Shore; Ramin Djawadi; Danny Elfman; Joe Hisaishi; Ennio Morricone; James Newton Howard; Trent Reznor & Atticus Ross; Junkie XL; Alan Silvestri; Thomas Newman; Michael Giacchino; Vangelis; Two Steps from Hell; Hildur Guðnadóttir; Alexandre Desplat; Cliff Martinez; Audiomachine"},
    "game": {"name": "Game OST", "artists": "C418; Toby Fox; Lena Raine; Christopher Larkin; Darren Korb; Mick Gordon; Austin Wintory; Jeremy Soule; Nobuo Uematsu; Koji Kondo; Gareth Coker; Jesper Kyd; Gustavo Santaolalla; Marcin Przybylowicz; P.T. Adamczyk; Keiichi Okabe; HOYO-MiX; Inon Zur; Garry Schyman; Disasterpeace; Yoko Shimomura; Martin O'Donnell; Olivier Deriviere"},
    # ---- India ------------------------------------------------------------
    "bollywood": {"name": "Bollywood", "artists": "Arijit Singh; Pritam; A.R. Rahman; Shreya Ghoshal; Vishal-Shekhar; Atif Aslam; KK; Sonu Nigam; Neha Kakkar; Mohit Chauhan; Amit Trivedi; Jubin Nautiyal; Darshan Raval; Sunidhi Chauhan; Sachin-Jigar; Shankar-Ehsaan-Loy; Kishore Kumar; Lata Mangeshkar; Mohd. Rafi; Mohd Rafi; Kumar Sanu; Udit Narayan; R.D. Burman; Armaan Malik; Vishal Mishra; Himesh Reshammiya; Ankit Tiwari; Mithoon; Amaal Mallik; Tanishk Bagchi; Sachet-Parampara; Jeet Gannguli; Stebin Ben; Asees Kaur; Dhvani Bhanushali; Tulsi Kumar; Neeti Mohan; Monali Thakur; Palak Muchhal; Javed Ali; Benny Dayal; Shilpa Rao; Rekha Bhardwaj; Jonita Gandhi; Papon; Mustafa Zahid; Shafqat Amanat Ali; Roop Kumar Rathod; Lucky Ali; Salim-Sulaiman; Ajay-Atul; Vishal Bhardwaj; Anu Malik; Nadeem-Shravan; Jatin-Lalit; Laxmikant-Pyarelal; Kalyanji-Anandji; Rajesh Roshan; Bappi Lahiri; Asha Bhosle; Mukesh; Hemant Kumar; Manna Dey; Alka Yagnik; Kavita Krishnamurthy; Sadhana Sargam; Anuradha Paudwal; Abhijeet; Suresh Wadkar; Shaan; Vinod Rathod; Raghav Chaitanya; Faheem Abdullah; Akhil Sachdeva; Payal Dev; Sanam; Yasser Desai; Ash King; Nikhita Gandhi; Sukhwinder Singh; Mika Singh; Kanika Kapoor; Rochak Kohli; Nikhil D'Souza; Clinton Cerejo; Arko; Altamash Faridi; Shashwat Sachdev; Varun Jain; Madhubanti Bagchi; Sunny M.R.; Sohail Sen; Anand Raj Anand; Sajid-Wajid; Vishal Dadlani; Shahid Mallya; Harshdeep Kaur"},
    "devotional": {"name": "Devotional", "artists": "Anup Jalota; Hari Om Sharan; Lakhbir Singh Lakkha; Narendra Chanchal; Hansraj Raghuwanshi; Maithili Thakur; Swasti Mehul; Shankar Mahadevan; Gulshan Kumar; Sadhguru Sounds of Isha; Sounds of Isha; Krishna Das; Jaya Kishori; Devi Chitralekha; Gajendra Pratap Singh; Madhavas Rock Band; Kanhaiya Mittal; Agam Aggarwal; Nikunj Kamra; Simpal Kharel"},
    "punjabi": {"name": "Punjabi", "artists": "Diljit Dosanjh; AP Dhillon; Sidhu Moose Wala; Karan Aujla; Shubh; Ammy Virk; Harrdy Sandhu; B Praak; Guru Randhawa; Jassie Gill; Jordan Sandhu; Amrinder Gill; Gippy Grewal; Garry Sandhu; Arjan Dhillon; Cheema Y; Satinder Sartaaj; Babbu Maan; Nirvair Pannu; Panjabi MC"},
    "tamil": {"name": "Tamil", "artists": "Anirudh Ravichander; Yuvan Shankar Raja; Harris Jayaraj; G.V. Prakash Kumar; Santhosh Narayanan; Sid Sriram; D. Imman; Ilaiyaraaja; Hiphop Tamizha; Sam C.S.; Vijay Antony; S.P. Balasubrahmanyam; Sean Roldan; Dhanush; Pradeep Kumar"},
    "telugu": {"name": "Telugu", "artists": "Devi Sri Prasad; S. Thaman; Thaman; M.M. Keeravaani; Mani Sharma; Mickey J. Meyer; Anurag Kulkarni; Ram Miriyala; Hesham Abdul Wahab; Gopi Sundar; Bheems Ceciroleo; Anup Rubens; Vishal Chandrashekhar; Chakri; Rahul Sipligunj; Mangli"},
    "odia": {"name": "Odia", "artists": "Humane Sagar; Ananya Sritam Nanda; Aseema Panda; Swayam Padhi; Satyajeet Pradhan; Mantu Chhuria; Antara Chakrabarty; Asima Panda; Kuldeep Pattanaik; Diptirekha Padhi; Sohini Mishra; Babul Supriyo; Prem Anand; Abhijit Majumdar; Tarique Aziz; Nibedita; Bibhu Kishore; Ira Mohanty; Akshaya Mohanty; Sangeeta Mahapatra; Lipsa Mahapatra; RS Kumar; Udit Narayan Odia; Namita Agrawal; Bhikari Bal; Sourin Bhatt; Krishna Beura"},
    "indianindie": {"name": "Indian Indie", "artists": "Prateek Kuhad; Anuv Jain; The Local Train; When Chai Met Toast; Ritviz; Nucleya; Lifafa; Peter Cat Recording Co.; The Yellow Diary; Taba Chake; Mitraz; Zaeden; Kamakshi Khanna; Dhruv Visvanath; Osho Jain; Aditya Rikhari; Indian Ocean; Agnee; Jasleen Royal; Bharat Chauhan; Parekh & Singh"},
    "sufi": {"name": "Ghazal & Sufi", "artists": "Nusrat Fateh Ali Khan; Jagjit Singh; Rahat Fateh Ali Khan; Ghulam Ali; Mehdi Hassan; Abida Parveen; Pankaj Udhas; Kailash Kher; Hariharan; Wadali Brothers; Farida Khanum; Begum Akhtar; Nooran Sisters; Ali Sethi; Talat Aziz; Hans Raj Hans"},
    "hindustani": {"name": "Indian Classical", "artists": "Ravi Shankar; Zakir Hussain; Pandit Hariprasad Chaurasia; Pt. Hariprasad Chaurasia; Shivkumar Sharma; Ustad Bismillah Khan; Bhimsen Joshi; Ali Akbar Khan; Anoushka Shankar; Kishori Amonkar; Kumar Gandharva; Vilayat Khan; Amjad Ali Khan; Nikhil Banerjee; M.S. Subbulakshmi; Rashid Khan; Dr. L. Subramaniam; Vishwa Mohan Bhatt; Rakesh Chaurasia"},
}

# Other ways people type a genre in a vibe search. The genre's own name always counts.
ALIASES: dict[str, str] = {
    "synthwave": "retrowave; outrun", "edm": "festival; big room", "dnb": "drum and bass; drum n bass; jungle",
    "dubstep": "dubstep; bass music", "lofi": "lofi; lo fi; chillhop", "hiphop": "hip hop; rap; boom bap",
    "desihiphop": "desi hip hop; desi rap; hindi rap; indian rap", "rnb": "rnb; r and b", "soul": "soul; funk; motown",
    "kpop": "kpop", "jpop": "jpop; anime", "latin": "reggaeton; salsa", "afrobeats": "afrobeat; amapiano",
    "punk": "punk; emo", "score": "film score; movie score; cinematic", "game": "video game; 8 bit; 8bit; chiptune; game music",
    "punjabi": "bhangra", "odia": "ollywood", "indianindie": "hindi indie",
    "sufi": "ghazal; sufi; qawwali", "devotional": "bhajan; bhakti; mantra; aarti; kirtan", "hindustani": "sitar; tabla; raga; hindustani; carnatic", "techno": "rave",
    "metal": "heavy metal; death metal", "classical": "symphony", "country": "americana",
}


def artists(key: str) -> list[str]:
    seen, out = set(), []
    for a in GENRES[key]["artists"].split(";"):
        a = a.strip()
        if a and a.lower() not in seen:
            seen.add(a.lower())
            out.append(a)
    return out


if __name__ == "__main__":
    print(len(GENRES), "genres,", sum(len(artists(g)) for g in GENRES), "artists")
