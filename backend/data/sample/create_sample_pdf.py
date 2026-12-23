"""Generate a sample 5-page educational textbook chapter PDF on Sound using PyMuPDF."""

from pathlib import Path
import fitz

CHAPTER_PAGES = [
    (
        "Chapter 12: Sound — Production and Vibration",
        [
            "12.1 What is Sound?",
            (
                "Sound is a form of energy that produces a sensation of hearing in our ears. "
                "Every sound around us—whether from a musical instrument, a ringing school bell, "
                "or a human voice—is produced by a vibrating object. Vibration means a rapid "
                "to-and-fro or back-and-forth motion of an object about its mean position."
            ),
            "Activity: Vibrating Bell",
            (
                "When you strike a metal school bell with a hammer, the bell starts vibrating rapidly "
                "and produces a ringing sound. If you gently touch the ringing bell with your finger, "
                "you can feel the vibrations. As soon as you hold the bell tightly with your hand, "
                "the vibrations stop and the sound also stops immediately. Similarly, a plucked guitar "
                "string or a struck tuning fork vibrates to produce sound."
            ),
            (
                "In humans, sound is produced by the voice box, also called the larynx. Two vocal cords "
                "are stretched across the voice box with a narrow slit between them. When air from the "
                "lungs is forced through this slit, the vocal cords vibrate and produce sound."
            ),
        ],
    ),
    (
        "12.2 Propagation of Sound Through a Medium",
        [
            "How Does Sound Travel?",
            (
                "Sound always requires a material medium such as air, water, or steel to travel from "
                "the source to the listener. Sound cannot travel through a vacuum because there are "
                "no particles to pass the vibrations along. For example, if an electric bell is placed "
                "inside a sealed glass bell jar and the air is pumped out, the ringing sound becomes "
                "fainter and eventually disappears even though the hammer still strikes the bell."
            ),
            "Compressions and Rarefactions",
            (
                "When an object vibrates in air, it pushes the nearby air particles forward, creating "
                "a region of high pressure and high particle density called a compression (C). When "
                "the vibrating object moves backward, it creates a region of low pressure and low "
                "density called a rarefaction (R). As the object continues vibrating back and forth, "
                "a series of compressions and rarefactions travels outward through the medium."
            ),
            (
                "Because the air particles oscillate back and forth parallel to the direction in which "
                "the wave travels, sound is classified as a longitudinal mechanical wave. Note that "
                "the air particles themselves do not travel all the way from the bell to your ear; "
                "only the disturbance and energy propagate forward."
            ),
        ],
    ),
    (
        "12.3 Characteristics of Sound Waves",
        [
            "Frequency and Pitch",
            (
                "The number of complete oscillations or vibrations per second is called the frequency "
                "of the sound wave. Frequency is measured in hertz (Hz), where 1 Hz equals one "
                "vibration per second. Pitch is how our brain interprets the frequency of a sound. "
                "A high-frequency vibration produces a high-pitched (shrill) sound, such as a whistle "
                "or a bird's chirp. A low-frequency vibration produces a low-pitched (deep) sound, "
                "such as a bass drum."
            ),
            "Amplitude and Loudness",
            (
                "The maximum displacement of a vibrating particle from its central rest position is "
                "called the amplitude of the wave. Loudness of a sound depends directly on its "
                "amplitude: a larger amplitude carries more vibrational energy and produces a louder "
                "sound, while a smaller amplitude produces a soft sound. For instance, striking a drum "
                "hard makes its membrane vibrate with a larger amplitude, creating a louder beat. "
                "Loudness is commonly measured in decibels (dB)."
            ),
            "Speed of Sound",
            (
                "Sound travels fastest in solids, slower in liquids, and slowest in gases because "
                "particles are packed most closely in solids. In dry air at room temperature (20 °C), "
                "the speed of sound is approximately 343 meters per second (m/s)."
            ),
        ],
    ),
    (
        "12.4 Reflection of Sound and Echoes",
        [
            "Bouncing Back of Sound",
            (
                "Just like light bounces off a mirror, sound waves bounce back when they strike a "
                "hard, smooth surface such as a brick wall, a hillside, or a tall building. This "
                "phenomenon is called the reflection of sound. Soft and porous materials like curtains, "
                "carpets, and acoustic foam absorb sound instead of reflecting it."
            ),
            "Echo and Reverberation",
            (
                "An echo is a distinct reflected sound heard separately after the original sound. "
                "Because the human brain retains the sensation of a sound for about 0.1 seconds "
                "(persistence of hearing), the reflected sound must arrive at least 0.1 seconds after "
                "the original sound to be heard as a clear echo. At a speed of 344 m/s in air, sound "
                "covers 34.4 meters in 0.1 seconds, so the reflecting obstacle must be at least "
                "17.2 meters away from the listener."
            ),
            (
                "Repeated reflections of sound in a large hall or auditorium cause the sound to persist "
                "for a short time; this is known as reverberation. Excessive reverberation makes speech "
                "unclear, so auditoriums use sound-absorbing panels on walls and ceilings."
            ),
        ],
    ),
    (
        "12.5 The Human Ear and Audible Range",
        [
            "How We Hear Sound",
            (
                "The human ear has three main parts: the outer ear, the middle ear, and the inner ear. "
                "The outer ear (pinna) collects sound waves from the surroundings and directs them "
                "through the ear canal to a thin, stretched membrane called the eardrum (tympanic "
                "membrane). When compressions and rarefactions strike the eardrum, it begins to vibrate."
            ),
            (
                "These vibrations are amplified by three tiny bones in the middle ear—the hammer "
                "(malleus), anvil (incus), and stirrup (stapes)—and passed into the inner ear. Inside "
                "the inner ear, a snail-shaped organ called the cochlea converts the mechanical "
                "vibrations into electrical nerve signals. The auditory nerve then carries these "
                "signals to the brain, which interprets them as recognizable sounds."
            ),
            "Audible Range, Infrasound, and Ultrasound",
            (
                "The normal audible frequency range for humans is from 20 Hz to 20,000 Hz (20 kHz). "
                "Sounds with frequencies below 20 Hz are called infrasound (produced by earthquakes "
                "and elephants). Sounds with frequencies above 20,000 Hz are called ultrasound "
                "(used by bats for echolocation and in medical ultrasound imaging)."
            ),
        ],
    ),
]


def build_sample_pdf(output_path: Path) -> Path:
    """Create the multi-page sample Sound chapter PDF at output_path."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()

    for page_num, (title, paragraphs) in enumerate(CHAPTER_PAGES, start=1):
        page = doc.new_page(width=595, height=842)  # A4
        y = 60
        page.insert_text((50, y), title, fontsize=16, fontname="helv", color=(0.06, 0.09, 0.16))
        y += 32

        for para in paragraphs:
            is_heading = len(para) < 55 and not para.endswith(".")
            if is_heading:
                page.insert_text((50, y), para, fontsize=12.5, fontname="hebo", color=(0.12, 0.25, 0.68))
                y += 20
            else:
                rect = fitz.Rect(50, y, 545, 780)
                rc = page.insert_textbox(
                    rect,
                    para,
                    fontsize=10.5,
                    fontname="helv",
                    color=(0.2, 0.25, 0.33),
                    align=0,
                )
                # Approximate vertical advance based on character count
                lines = max(2, (len(para) // 82) + 2)
                y += lines * 14 + 10
                if rc < 0:
                    y += 20

        page.insert_text((285, 812), f"Page {page_num}", fontsize=9, fontname="helv", color=(0.45, 0.5, 0.58))

    doc.save(str(output_path))
    doc.close()
    return output_path


if __name__ == "__main__":
    out = Path(__file__).resolve().parent / "sound_chapter.pdf"
    build_sample_pdf(out)
    print(f"Created sample PDF at {out}")
