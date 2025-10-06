import React, { useState } from 'react';
import { SafeAreaView, Text, Button } from 'react-native';


export default function App() {
const [out, setOut] = useState('');
const PING = async () => {
try {
const res = await fetch('http://10.0.2.2:8000/health'); // Android emulator host
setOut(JSON.stringify(await res.json()));
} catch (e) { setOut(String(e)); }
};
return (
<SafeAreaView>
<Text>Expense API RN Demo</Text>
<Button title="Ping /health" onPress={PING} />
<Text>{out}</Text>
</SafeAreaView>
);
}