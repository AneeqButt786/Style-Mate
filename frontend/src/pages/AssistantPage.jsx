import React, { useEffect, useRef, useState } from "react";
import { api } from "../lib/api";
import { Send, Sparkles, Mic, MicOff } from "lucide-react";
import { toast } from "sonner";

const STARTERS = [
    "What should I wear to a gallery opening in autumn?",
    "Build me a capsule wardrobe in neutrals.",
    "Pair the camel overcoat for a weekend brunch.",
    "I want minimal pieces that travel well — ideas?",
];

const SR = typeof window !== "undefined" && (window.SpeechRecognition || window.webkitSpeechRecognition);

export default function AssistantPage() {
    const [messages, setMessages] = useState([]);
    const [input, setInput] = useState("");
    const [sessionId, setSessionId] = useState(null);
    const [sending, setSending] = useState(false);
    const [listening, setListening] = useState(false);
    const endRef = useRef(null);
    const recogRef = useRef(null);

    useEffect(() => {
        endRef.current?.scrollIntoView({ behavior: "smooth" });
    }, [messages, sending]);

    const send = async (text) => {
        const content = (text ?? input).trim();
        if (!content) return;
        setInput("");
        setMessages((m) => [...m, { role: "user", content }]);
        setSending(true);
        try {
            const { data } = await api.post("/assistant/chat", { session_id: sessionId, message: content });
            setSessionId(data.session_id);
            setMessages((m) => [...m, { role: "assistant", content: data.reply }]);
        } catch (e) {
            setMessages((m) => [...m, { role: "assistant", content: "Sorry, I couldn't respond just now. Try again in a moment." }]);
        } finally {
            setSending(false);
        }
    };

    const toggleVoice = () => {
        if (!SR) {
            toast.error("Voice input not supported in this browser. Try Chrome or Edge.");
            return;
        }
        if (listening && recogRef.current) {
            recogRef.current.stop();
            return;
        }
        const recog = new SR();
        recog.lang = "en-US";
        recog.interimResults = true;
        recog.continuous = false;
        recog.onresult = (ev) => {
            const transcript = Array.from(ev.results).map((r) => r[0].transcript).join("");
            setInput(transcript);
        };
        recog.onerror = (ev) => {
            toast.error(`Voice error: ${ev.error}`);
            setListening(false);
        };
        recog.onend = () => setListening(false);
        recog.start();
        recogRef.current = recog;
        setListening(true);
    };

    return (
        <div className="max-w-4xl mx-auto px-6 md:px-10 py-12 md:py-16" data-testid="assistant-page">
            <div className="eyebrow mb-3 flex items-center gap-2"><Sparkles className="w-3.5 h-3.5" /> AI Stylist</div>
            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl tracking-tight mb-3">Your private stylist.</h1>
            <p className="text-[#555] max-w-2xl mb-10">
                Trained on the StyleMate vernacular. Speak or type — outfits, pairings, occasion-specific looks, weather-aware advice.
            </p>

            <div className="ai-panel">
                <div className="p-6 md:p-8 min-h-[420px] max-h-[60vh] overflow-y-auto" data-testid="chat-thread">
                    {messages.length === 0 && !sending ? (
                        <div>
                            <div className="font-display text-2xl tracking-tight mb-6">Where shall we begin?</div>
                            <div className="grid sm:grid-cols-2 gap-3">
                                {STARTERS.map((s, i) => (
                                    <button
                                        key={i}
                                        onClick={() => send(s)}
                                        className="text-left text-sm p-4 bg-white border border-[#E5E5E5] hover:border-[#0A0A0A] transition"
                                        data-testid={`starter-${i}`}
                                    >
                                        {s}
                                    </button>
                                ))}
                            </div>
                        </div>
                    ) : (
                        <div className="space-y-4">
                            {messages.map((m, i) => (
                                <div key={i} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`} data-testid={`msg-${m.role}-${i}`}>
                                    <div
                                        className={`max-w-[80%] px-4 py-3 text-[15px] leading-relaxed ${
                                            m.role === "user" ? "bubble-user" : "bubble-ai"
                                        }`}
                                    >
                                        {m.content}
                                    </div>
                                </div>
                            ))}
                            {sending && (
                                <div className="flex justify-start">
                                    <div className="bubble-ai px-4 py-3 flex gap-1.5">
                                        <span className="w-1.5 h-1.5 bg-[#888] rounded-full animate-pulse" />
                                        <span className="w-1.5 h-1.5 bg-[#888] rounded-full animate-pulse" style={{ animationDelay: "150ms" }} />
                                        <span className="w-1.5 h-1.5 bg-[#888] rounded-full animate-pulse" style={{ animationDelay: "300ms" }} />
                                    </div>
                                </div>
                            )}
                            <div ref={endRef} />
                        </div>
                    )}
                </div>

                <div className="p-4 border-t border-[#E5E5E5] bg-white/60">
                    <div className="flex items-center gap-2">
                        <button
                            type="button"
                            onClick={toggleVoice}
                            className={`p-3 transition ${listening ? "bg-[#D90429] text-white animate-pulse" : "bg-[#F8F8F7] hover:bg-[#EAEAEA] text-[#0A0A0A]"}`}
                            aria-label={listening ? "Stop voice" : "Start voice"}
                            data-testid="voice-toggle-btn"
                        >
                            {listening ? <MicOff className="w-4 h-4" strokeWidth={1.8} /> : <Mic className="w-4 h-4" strokeWidth={1.8} />}
                        </button>
                        <input
                            value={input}
                            onChange={(e) => setInput(e.target.value)}
                            onKeyDown={(e) => {
                                if (e.key === "Enter" && !e.shiftKey) {
                                    e.preventDefault();
                                    send();
                                }
                            }}
                            placeholder={listening ? "Listening…" : "Ask your stylist…"}
                            className="input-line !border-b-0 !py-3"
                            data-testid="chat-input"
                        />
                        <button
                            className="btn-primary !py-3 !px-5"
                            onClick={() => send()}
                            disabled={sending || !input.trim()}
                            data-testid="chat-send"
                        >
                            <Send className="w-4 h-4" strokeWidth={1.8} />
                        </button>
                    </div>
                </div>
            </div>
        </div>
    );
}
