function onDonationSubmit(e) {
  if (!e || !e.values || e.values.length < 4) {
    throw new Error("Expected form values: timestamp, item, quantity, donor.");
  }
  const [timestamp, item, qty, donor] = e.values;
  const recipient = PropertiesService.getScriptProperties().getProperty("COORDINATOR_EMAIL");
  if (!recipient) throw new Error("Set COORDINATOR_EMAIL in Apps Script project properties first.");
  MailApp.sendEmail({
    to: recipient,
    subject: `New Pantry Donation: ${qty}x ${item}`,
    body: `${donor} logged ${qty}x ${item} at ${timestamp}. Update the pantry inventory when sorted.`
  });
}
