def highlight_elements(driver, selector):
    elements = driver.find_elements(By.CSS_SELECTOR, selector)
    if not elements:
        print("⚠️ No elements matched the selector.")
        return
    for el in elements:
        driver.execute_script(
            "arguments[0].style.border='3px solid red'; arguments[0].style.backgroundColor='yellow';",
            el
        )
    print(f"✅ Highlighted {len(elements)} element(s) for selector: {selector}")