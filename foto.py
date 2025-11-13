from openai import OpenAI

client = OpenAI(
    api_key="sk-proj-xxxx'  # Wstaw swój klucz API tutaj
")
exercises = ["Knees to chest", "Plank", "Mountain climbers", "Jump squats", "Lunges"]
for ex in exercises:
    prompt = (
        f"Wysportowana młoda kobieta w szarym stroju sportowym wykonująca ćwiczenie {ex} "
        "na tle sali gimnastycznej. Proporcje 2:4 (szeroka kompozycja), reszta tła czarna."
    )
    result = client.images.generate(
        model="gpt-image-1",
        prompt=prompt,
        size="1536x1024",  # proporcja ~2:1 (możesz użyć też 1024x512)
    )
    image_url = result.data[0].url
    print(f"{ex}: {image_url}")

    image_bytes = requests.get(image_url).content
    with open(f"{ex.replace(' ', '_')}.png", "wb") as f:
        f.write(image_bytes)
