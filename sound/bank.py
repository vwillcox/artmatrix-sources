# The sound bank: every sound the plugins can ask the Tiny FX for, and how it is made
# from the recordings in raw/ (see raw/SOURCES.md for each file's page and licence).
# tools/make_bank.py builds bank/ from this.
#
# name      what the plugins call it (w_ Weather Scenes, s_ Seaside, r_ Coral Reefs,
#           t_ tropical reef)
# src       the recording; start and length in seconds
# loop      a bed that repeats (its last xfade seconds blend into its start), else a one-off
# rate      22050, or 11025 for deep sounds (half the space; nothing above 5.5 kHz)
# hp, lp    high- and low-pass filter corners, Hz
# layers    more parts mixed in: (src, start, gain dB)
# hail      ticks of hail added over it, so many a second
# gain_db   louder or quieter than the bank's usual level
# credit    for CREDITS.txt
#
# Cut points were picked from tools/survey.py: the steadiest stretch of a recording for a
# bed, and just before a loud, sharp moment for a one-off, so that it lands about 0.25 s
# in (Seaside times its waves to that).

BSB = "Joseph Sardin, BigSoundBank.com (CC0)"
BSB_DC = "DenisChardonnet, BigSoundBank.com (CC0)"
NOAA_PA = "NOAA Fisheries, Passive Acoustics Branch (public domain)"
NOAA = "NOAA (public domain)"
NPS = "National Park Service (public domain)"
SANCTSOUND = "NOAA Office of National Marine Sanctuaries and U.S. Navy, SanctSound, via NOAA NCEI (public domain)"
PMEL = "NOAA PMEL Acoustics Program (public domain)"

R = "raw/"
SOUNDS = [
    # ---------------------------------------------------------------- Weather Scenes
    dict(name="w_rain1", src=R + "weather/light-rain-terrace-bsb/1019-summer-rain-on-terrace.wav",
         start=31, length=12, loop=True, hp=120, credit="light rain: Summer rain on terrace, " + BSB),
    dict(name="w_rain3", src=R + "weather/rain-concrete-bsb/1289-rain-on-concrete.wav",
         start=1, length=12, loop=True, hp=100,
         layers=[(R + "weather/rain-concrete-bsb/1289-rain-on-concrete.wav", 28, -1),
                 (R + "weather/light-rain-terrace-bsb/1019-summer-rain-on-terrace.wav", 60, -4)],
         credit="heavy rain: Rain on concrete and Summer rain on terrace, " + BSB + ", layered"),
    dict(name="w_hail", src=R + "weather/rain-concrete-bsb/1289-rain-on-concrete.wav",
         start=40, length=10, loop=True, hp=100, hail=22,
         credit="hail: Rain on concrete, " + BSB + ", with hail ticks made for this project"),
    dict(name="w_wind1", src=R + "weather/wind-tall-grass-bsb/0908-wind-in-tall-grass.wav",
         start=31, length=12, loop=True, hp=60, credit="breeze: Wind in tall grass, " + BSB),
    dict(name="w_wind2", src=R + "weather/wind-strong-village-bsb/0625-strong-wind-in-a-village.wav",
         start=31, length=12, loop=True, rate=11025, hp=40, credit="strong wind: Strong wind in a village, " + BSB),
    dict(name="w_birds", src=R + "weather/birds-dawnchorus-uk-commons/Dawnchorus-uk.ogg",
         start=280, length=16, loop=True, hp=300, xfade=2.0,
         credit="birdsong: Dawn chorus UK, Silas S. Brown, Wikimedia Commons (public domain)"),
    dict(name="w_night", src=R + "weather/night-evening-gironde-bsb/1066-evening-in-gironde.ogg",
         start=76, length=12, loop=True, hp=150, credit="summer night: Evening in Gironde, " + BSB),
    dict(name="w_owl", src=R + "weather/night-tawny-owls-bsb/0429-tawny-owls.wav",
         start=5.2, length=4, hp=150, fade_out=0.6, credit="owl: Tawny owls, " + BSB),
    dict(name="w_thunder1", src=R + "weather/thunder-storm-stephan-commons/Storm_thunderbolts.ogg",
         start=68.0, length=7, rate=11025, fade_out=1.5,
         credit="near thunder: Storm thunderbolts, stephan (pdsounds.org), Wikimedia Commons (public domain)"),
    dict(name="w_thunder2", src=R + "weather/thunder-finland-commons/Tonitrus.ogg",
         start=12.9, length=6, rate=11025, fade_in=0.15, fade_out=1.5,
         credit="far thunder: Tonitrus, Oona Räisänen, Wikimedia Commons (public domain)"),
    dict(name="w_thunder3", src=R + "weather/thunder-nps/nri-Thunder.mp3",
         start=12.4, length=6, rate=11025, fade_in=0.15, fade_out=1.5, credit="far thunder: Thunder, " + NPS),
    dict(name="w_firework1", src=R + "weather/fireworks-part-commons/Part_of_fireworks.ogg",
         start=4.95, length=2.2, rate=11025, fade_out=0.5,
         credit="firework: Part of fireworks, stephan (pdsounds.org), Wikimedia Commons (public domain)"),
    dict(name="w_firework2", src=R + "weather/fireworks-part-commons/Part_of_fireworks.ogg",
         start=10.1, length=2.5, rate=11025, fade_out=0.5,
         credit="firework: Part of fireworks, stephan (pdsounds.org), Wikimedia Commons (public domain)"),
    dict(name="w_firework3", src=R + "weather/fireworks-piece-commons/Fireworks_piece.ogg",
         start=47.7, length=2.5, rate=11025, fade_out=0.5,
         credit="firework: Fireworks piece, stephan (pdsounds.org), Wikimedia Commons (public domain)"),

    # ---------------------------------------------------------------- Seaside
    dict(name="s_sea", src=R + "seaside/sea-waves-atlantic-bsb/0698-sea-waves-atlantic.wav",
         start=40, length=14, loop=True, rate=11025, hp=60, lp=2500, xfade=2.0,
         credit="the sea: Sea waves Atlantic, " + BSB + ", softened"),
    dict(name="s_wave1", src=R + "seaside/beach-small-waves-bsb/0265-beach-small-waves.wav",
         start=15.1, length=3.0, hp=80, fade_out=0.8, credit="small wave: Beach small waves, " + BSB_DC),
    dict(name="s_wave2", src=R + "seaside/beach-small-waves-bsb/0265-beach-small-waves.wav",
         start=29.15, length=3.2, hp=80, fade_out=0.8, credit="wave: Beach small waves, " + BSB_DC),
    dict(name="s_wave3", src=R + "seaside/small-waves-froth-bsb/1447-small-waves-froth-and-beach.wav",
         start=85.5, length=3.5, hp=60, fade_out=0.9, credit="bigger wave: Small waves, froth and beach, " + BSB),
    dict(name="s_wash", src=R + "seaside/beach-small-waves-bsb/0265-beach-small-waves.wav",
         start=17.0, length=3.0, hp=200, fade_in=0.4, fade_out=0.9,
         credit="backwash: Beach small waves, " + BSB_DC),
    dict(name="s_gull1", src=R + "seaside/gulls-harbour-bsb/2573-gulls-on-the-harbor.wav",
         start=15.35, length=1.9, rate=11025, hp=300, fade_out=0.3, credit="gull: Gulls on the harbor, " + BSB),
    dict(name="s_gull2", src=R + "seaside/gulls-harbour-bsb/2573-gulls-on-the-harbor.wav",
         start=26.4, length=1.9, rate=11025, hp=300, fade_out=0.3, credit="gull: Gulls on the harbor, " + BSB),
    dict(name="s_gull3", src=R + "seaside/gulls-harbour-bsb/2573-gulls-on-the-harbor.wav",
         start=43.9, length=1.9, rate=11025, hp=300, fade_out=0.3, credit="gull: Gulls on the harbor, " + BSB),
    dict(name="s_gull4", src=R + "seaside/herring-gull-xc707075-commons/XC707075_European_Herring_Gull.mp3",
         start=7.2, length=2.0, rate=11025, hp=300, fade_out=0.3,
         credit="herring gull: XC707075, Sonothèque ADVL via xeno-canto (CC0)"),

    # ---------------------------------------------------------------- Coral Reefs
    dict(name="r_bed", src=R + "reef/reef-soundscape-graysreef-noaa/Sdsc01-GRNMS-soundscape-clip.mp3",
         start=9, length=12, loop=True, rate=11025, lp=1500, credit="reef water: Gray's Reef soundscape, " + NOAA_PA),
    dict(name="r_shrimp", src=R + "reef/snapping-shrimp-graysreef-noaa/20211221-gr-snapshrimp.wav",
         start=3, length=12, loop=True, hp=1500, credit="snapping shrimp: Gray's Reef, " + NOAA),
    dict(name="r_fish1", src=R + "reef/fish-red-grouper-noaa/Epmo-pulses-red-grouper-clip.mp3",
         start=3.5, length=1.6, rate=11025, fade_out=0.3, credit="red grouper: " + NOAA_PA),
    dict(name="r_fish2", src=R + "reef/fish-red-grouper-noaa/Epmo-pulses-red-grouper-clip.mp3",
         start=21.75, length=1.6, rate=11025, fade_out=0.3, credit="red grouper: " + NOAA_PA),
    dict(name="r_fish3", src=R + "reef/fish-toadfish-noaa/Opsp-tonal-toadfish-clip.mp3",
         start=1.45, length=1.4, rate=11025, fade_in=0.05, fade_out=0.3, credit="toadfish: " + NOAA_PA),
    dict(name="r_bubble1", src=R + "reef/bubbles-bsb/0150-water-bubbles.wav",
         start=5.5, length=1.2, fade_out=0.3, credit="bubbles: Water bubbles, " + BSB),
    dict(name="r_bubble2", src=R + "reef/bubbles-bsb/0150-water-bubbles.wav",
         start=11.75, length=1.2, fade_out=0.3, credit="bubbles: Water bubbles, " + BSB),
    dict(name="r_bubble3", src=R + "reef/bubbles-bsb/0150-water-bubbles.wav",
         start=24.75, length=1.2, fade_out=0.3, credit="bubbles: Water bubbles, " + BSB),
    dict(name="r_dolphin1", src=R + "reef/dolphin-common-whistles-noaa/Dede-whistles-common-dolphin-clip.mp3",
         start=13.0, length=3.5, hp=2000, fade_in=0.1, fade_out=0.4, credit="common dolphin whistles: " + NOAA_PA),
    dict(name="r_dolphin2", src=R + "reef/dolphin-bottlenose-noaa/Tutr-multisound-bottlenose-dolphin-clip.mp3",
         start=0.0, length=3.0, hp=1000, fade_out=0.4, credit="bottlenose dolphin: " + NOAA_PA),
    dict(name="r_whale1", src=R + "reef/humpback-song-noaa/Meno-song-humpback-clip.mp3",
         start=17.6, length=10, rate=11025, fade_in=0.3, fade_out=1.5, credit="humpback whale song: " + NOAA_PA),
    dict(name="r_whale2", src=R + "reef/humpback-song-noaa/Meno-song-humpback-clip.mp3",
         start=34.9, length=8, rate=11025, fade_in=0.3, fade_out=1.5, credit="humpback whale song: " + NOAA_PA),

    # ---------------------------------------------------------------- tropical reef
    # The SanctSound recordings are raw hydrophone data with a large DC offset: the high-pass
    # takes it out, or the levelling would measure the offset rather than the sound. The two
    # .flac files are excerpts of NOAA NCEI recordings: see raw/SOURCES.md
    dict(name="t_reef", src=R + "tropical/reef-hawaii-sanctsound-hi06/SanctSound_HI06_01_5373_200615031758_0-130s.flac",
         start=50.6, length=12, loop=True, hp=100, xfade=2.0,
         credit="tropical reef: snapping shrimp and reef fish off northwest Hawai'i island, SanctSound site HI06, " + SANCTSOUND),
    dict(name="t_chorus", src=R + "tropical/fishchorus-floridakeys-sanctsound-fk02/SanctSound_FK02_01_671117353_20190415T193947Z_18311-18545s.flac",
         start=163, length=12, loop=True, rate=11025, hp=100, xfade=2.0,
         credit="evening reef fish chorus: Eastern Sambo reef, Florida Keys, SanctSound site FK02, " + SANCTSOUND),
    dict(name="t_damsel1", src=R + "tropical/damselfish-samoa-pmel/Damselfish_Clip_American_Samoa_Hydrophone.wav",
         start=19.5, length=1.0, rate=11025, hp=100, fade_out=0.15,
         credit="damselfish: National Park of American Samoa hydrophone, " + PMEL),
    dict(name="t_damsel2", src=R + "tropical/damselfish-samoa-pmel/Damselfish_Clip_American_Samoa_Hydrophone.wav",
         start=5.7, length=1.0, rate=11025, hp=100, fade_out=0.15,
         credit="damselfish: National Park of American Samoa hydrophone, " + PMEL),
    dict(name="t_humpback", src=R + "tropical/humpback-maui-hihwnms/20210218-hihwnms-sanctsound-hi01-01-hwsong-20190216T045823Z.wav",
         start=5.3, length=9.4, rate=11025, hp=40, fade_in=0.3, fade_out=0.5,
         credit="humpback whale song off Olowalu, Maui: Hawaiian Islands Humpback Whale National Marine Sanctuary, " + NOAA),
]
