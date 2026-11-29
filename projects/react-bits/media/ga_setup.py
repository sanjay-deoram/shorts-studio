# Turn up the Gradient ASCII demo so the motion reads at popup size (React Bits "Customize" scrubbers).
targets = {"Speed": 0.85, "Flow": 0.6, "Flicker": 0.6, "Scramble Radius": 0.75}  # fraction along each track
for name, frac in targets.items():
    tracks = page.locator("[role=slider].scrubber-track")
    for k in range(tracks.count()):
        t = tracks.nth(k)
        label = t.evaluate("e => e.closest('[class]').parentElement.innerText")
        if label.split("\n")[0].strip() == name:
            t.scroll_into_view_if_needed()
            box = t.bounding_box()
            page.mouse.click(box["x"] + box["width"] * frac, box["y"] + box["height"] / 2)
            page.wait_for_timeout(200)
            print(name, "->", t.get_attribute("aria-valuenow"))
            break
