import React, { useCallback, useRef, useState, useEffect } from 'react';
import { Mic, Volume2, VolumeX } from 'lucide-react';
import toast from 'react-hot-toast';

// Type guard for browser Speech API
interface SpeechRecognitionEvent extends Event {
  results: SpeechRecognitionResultList;
  resultIndex: number;
}

interface SpeechRecognitionErrorEvent extends Event {
  error: string;
}

interface SpeechRecognitionResultList {
  length: number;
  item(index: number): SpeechRecognitionResult;
  [index: number]: SpeechRecognitionResult;
}

interface SpeechRecognitionResult {
  length: number;
  item(index: number): SpeechRecognitionAlternative;
  [index: number]: SpeechRecognitionAlternative;
  isFinal: boolean;
}

interface SpeechRecognitionAlternative {
  transcript: string;
  confidence: number;
}

interface SpeechRecognitionObject extends EventTarget {
  continuous: boolean;
  interimResults: boolean;
  lang: string;
  start(): void;
  stop(): void;
  abort(): void;
  onstart: ((event: Event) => void) | null;
  onresult: ((event: SpeechRecognitionEvent) => void) | null;
  onerror: ((event: SpeechRecognitionErrorEvent) => void) | null;
  onend: ((event: Event) => void) | null;
}

interface UseVoiceModeReturn {
  isListening: boolean;
  transcript: string;
  isSpeaking: boolean;
  startListening: () => void;
  stopListening: () => void;
  speak: (text: string) => void;
  toggleAutoSpeak: () => void;
  autoSpeak: boolean;
}

// Custom hook for voice mode functionality
export function useVoiceMode(): UseVoiceModeReturn {
  const [isListening, setIsListening] = useState(false);
  const [transcript, setTranscript] = useState('');
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [autoSpeak, setAutoSpeak] = useState(false);
  const recognitionRef = useRef<SpeechRecognitionObject | null>(null);
  const utteranceRef = useRef<SpeechSynthesisUtterance | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);

  // Initialize speech recognition
  useEffect(() => {
    const SpeechRecognition =
      (window as any).SpeechRecognition ||
      (window as any).webkitSpeechRecognition;

    if (!SpeechRecognition) {
      return;
    }

    const recognition = new SpeechRecognition() as SpeechRecognitionObject;
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.lang = 'en-US';

    recognition.onstart = () => {
      setIsListening(true);
      setTranscript('');
    };

    recognition.onresult = (event: SpeechRecognitionEvent) => {
      let interimTranscript = '';

      for (let i = event.resultIndex; i < event.results.length; i += 1) {
        const transcriptSegment = event.results[i][0].transcript;

        if (event.results[i].isFinal) {
          setTranscript((prev) => `${prev}${transcriptSegment}`.trim());
        } else {
          interimTranscript += transcriptSegment;
        }
      }

      if (interimTranscript) {
        setTranscript(interimTranscript);
      }
    };

    recognition.onerror = (event: SpeechRecognitionErrorEvent) => {
      console.error('Speech recognition error:', event.error);
      if (event.error !== 'no-speech') {
        toast.error('Voice input requires Chrome or Edge');
      }
      setIsListening(false);
    };

    recognition.onend = () => {
      setIsListening(false);
    };

    recognitionRef.current = recognition;

    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.abort();
      }
    };
  }, []);

  const startListening = useCallback((): void => {
    if (!recognitionRef.current) {
      toast.error('Speech recognition not available');
      return;
    }

    try {
      setTranscript('');
      recognitionRef.current.start();
    } catch (err) {
      console.error('Error starting speech recognition:', err);
    }
  }, []);

  const stopListening = useCallback((): void => {
    if (!recognitionRef.current) return;

    try {
      recognitionRef.current.stop();
    } catch (err) {
      console.error('Error stopping speech recognition:', err);
    }
  }, []);

  const speak = useCallback((text: string): void => {
    // Stop any existing speech
    window.speechSynthesis.cancel();

    if (!text.trim()) return;

    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = 'en-US';

    // Try to find and use a good voice
    const voices = window.speechSynthesis.getVoices();
    const preferredVoices = [
      'Google UK English Female',
      'Samantha',
      'Victoria',
    ];

    const selectedVoice = voices.find(
      (voice) =>
        voice.lang.startsWith('en') &&
        preferredVoices.some((name) =>
          voice.name.toLowerCase().includes(name.toLowerCase())
        )
    ) || voices.find((voice) => voice.lang.startsWith('en'));

    if (selectedVoice) {
      utterance.voice = selectedVoice;
    }

    utterance.rate = 1;
    utterance.pitch = 1;
    utterance.volume = 1;

    utterance.onstart = () => {
      setIsSpeaking(true);
    };

    utterance.onend = () => {
      setIsSpeaking(false);
    };

    utterance.onerror = () => {
      setIsSpeaking(false);
    };

    utteranceRef.current = utterance;
    window.speechSynthesis.speak(utterance);
  }, []);

  const toggleAutoSpeak = useCallback((): void => {
    setAutoSpeak((prev) => !prev);
  }, []);

  // Stop speaking when user starts typing
  useEffect(() => {
    const handleInput = (): void => {
      if (isSpeaking) {
        window.speechSynthesis.cancel();
        setIsSpeaking(false);
      }
    };

    const inputElement = document.querySelector('textarea');
    if (inputElement) {
      inputElement.addEventListener('input', handleInput);
      return () => {
        inputElement.removeEventListener('input', handleInput);
      };
    }
  }, [isSpeaking]);

  return {
    isListening,
    transcript,
    isSpeaking,
    startListening,
    stopListening,
    speak,
    toggleAutoSpeak,
    autoSpeak,
  };
}

interface MicButtonProps {
  isListening: boolean;
  onPress: () => void;
  onRelease: () => void;
}

// Circular mic button with press-and-hold
export const MicButton: React.FC<MicButtonProps> = ({
  isListening,
  onPress,
  onRelease,
}) => {
  const [isPressed, setIsPressed] = useState(false);

  const handleMouseDown = (): void => {
    setIsPressed(true);
    onPress();
  };

  const handleMouseUp = (): void => {
    setIsPressed(false);
    onRelease();
  };

  const handleTouchStart = (): void => {
    setIsPressed(true);
    onPress();
  };

  const handleTouchEnd = (): void => {
    setIsPressed(false);
    onRelease();
  };

  return (
    <button
      onMouseDown={handleMouseDown}
      onMouseUp={handleMouseUp}
      onMouseLeave={handleMouseUp}
      onTouchStart={handleTouchStart}
      onTouchEnd={handleTouchEnd}
      className={`relative w-12 h-12 rounded-full transition-all ${
        isListening || isPressed
          ? 'bg-red-600 shadow-lg shadow-red-500/50'
          : 'bg-gray-700 hover:bg-gray-600'
      }`}
      title="Press and hold to record"
    >
      <Mic
        className={`absolute inset-0 m-auto ${
          isListening || isPressed ? 'animate-pulse' : ''
        }`}
        size={20}
        color="white"
      />
      {isListening && (
        <>
          <div className="absolute inset-0 rounded-full border-2 border-red-500 animate-pulse" />
          <div className="absolute inset-2 rounded-full border-2 border-red-400 animate-pulse" />
        </>
      )}
    </button>
  );
};

interface TranscriptPillProps {
  transcript: string;
  isListening: boolean;
}

// Floating pill showing live transcript
export const TranscriptPill: React.FC<TranscriptPillProps> = ({
  transcript,
  isListening,
}) => {
  if (!transcript && !isListening) return null;

  return (
    <div className="absolute bottom-full mb-2 left-1/2 transform -translate-x-1/2 z-50">
      <div
        className={`px-3 py-2 rounded-full text-sm text-white whitespace-nowrap max-w-xs overflow-hidden text-ellipsis transition-all ${
          isListening
            ? 'bg-red-600 shadow-lg shadow-red-500/50'
            : 'bg-green-600 shadow-lg shadow-green-500/50'
        }`}
      >
        {transcript || 'Listening...'}
      </div>
    </div>
  );
};

interface SpeakerBarsProps {
  isSpeaking: boolean;
}

// Animated speaker bars for TTS feedback
export const SpeakerBars: React.FC<SpeakerBarsProps> = ({ isSpeaking }) => {
  if (!isSpeaking) return null;

  return (
    <div className="flex items-center gap-1 px-3 py-2 rounded-lg bg-gradient-to-r from-cyan-600 to-blue-600">
      {[0, 1, 2].map((i) => (
        <div
          key={i}
          className="w-1 bg-white rounded-full"
          style={{
            height: `${8 + i * 4}px`,
            animation: `speak-bars 0.6s ease-in-out infinite`,
            animationDelay: `${i * 0.15}s`,
          }}
        />
      ))}
      <style>{`
        @keyframes speak-bars {
          0%, 100% { height: 8px; }
          50% { height: 16px; }
        }
      `}</style>
    </div>
  );
};

interface SpeakToggleProps {
  isActive: boolean;
  isSpeaking: boolean;
  onToggle: () => void;
}

// Toggle button for auto-speak feature
export const SpeakToggle: React.FC<SpeakToggleProps> = ({
  isActive,
  isSpeaking,
  onToggle,
}) => {
  return (
    <button
      onClick={onToggle}
      className={`p-2 rounded-lg transition-all flex items-center gap-2 text-xs ${
        isActive
          ? 'bg-cyan-600 text-white hover:bg-cyan-700'
          : 'bg-gray-700 text-gray-300 hover:bg-gray-600'
      }`}
      title={isActive ? 'Disable read aloud' : 'Enable read aloud'}
    >
      {isSpeaking ? (
        <>
          <SpeakerBars isSpeaking={true} />
        </>
      ) : isActive ? (
        <>
          <Volume2 size={16} />
          <span className="hidden sm:inline">Read aloud</span>
        </>
      ) : (
        <>
          <VolumeX size={16} />
          <span className="hidden sm:inline">Muted</span>
        </>
      )}
    </button>
  );
};

interface VoiceModeProps {
  onTranscriptReady: (transcript: string) => void;
  onAutoSpeakToggle?: (enabled: boolean) => void;
}

// Main VoiceMode component integrating all pieces
export function VoiceMode({
  onTranscriptReady,
  onAutoSpeakToggle,
}: VoiceModeProps): React.ReactElement | null {
  const {
    isListening,
    transcript,
    isSpeaking,
    startListening,
    stopListening,
    speak,
    toggleAutoSpeak,
    autoSpeak,
  } = useVoiceMode();

  const handleMicRelease = (): void => {
    stopListening();

    // Auto-submit if transcript has > 3 words
    if (transcript.trim()) {
      const wordCount = transcript.trim().split(/\s+/).length;
      if (wordCount > 3) {
        onTranscriptReady(transcript);
      }
    }
  };

  useEffect(() => {
    onAutoSpeakToggle?.(autoSpeak);
  }, [autoSpeak, onAutoSpeakToggle]);

  // Check if Speech Recognition is supported
  const isSupported =
    (window as any).SpeechRecognition ||
    (window as any).webkitSpeechRecognition;

  if (!isSupported) {
    return null;
  }

  return (
    <div className="relative flex flex-col gap-4">
      {/* Mic Button with Transcript Pill */}
      <div className="relative inline-flex">
        <MicButton
          isListening={isListening}
          onPress={startListening}
          onRelease={handleMicRelease}
        />
        {(transcript || isListening) && (
          <TranscriptPill transcript={transcript} isListening={isListening} />
        )}
      </div>

      {/* Speaker Toggle */}
      <SpeakToggle
        isActive={autoSpeak}
        isSpeaking={isSpeaking}
        onToggle={toggleAutoSpeak}
      />

      {/* Expose speak function via window for parent components */}
      {React.useMemo(() => {
        (window as any).__voiceSpeaker = speak;
        return null;
      }, [speak])}
    </div>
  );
}

// Export a utility function to speak from anywhere in the app
export function speakText(text: string): void {
  const speaker = (window as any).__voiceSpeaker;
  if (speaker) {
    speaker(text);
  }
}
