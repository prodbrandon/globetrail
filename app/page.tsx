"use client"

import { useState, useRef, useEffect } from "react"
import dynamic from "next/dynamic"
import RotatingEarth from "@/components/rotating-earth"
import ChatbotSection from "@/components/chatbot-section"
import { MessageSquare, X } from "lucide-react"
import { Button } from "@/components/ui/button"

interface City {
  name: string
  lng: number
  lat: number
  country: string
}

// Dynamically import the globe component with SSR disabled
const ReactGlobeEarth = dynamic(() => import("@/components/react-globe-earth"), {
  ssr: false,
  loading: () => (
    <div className="w-full h-full flex items-center justify-center">
      <div className="flex flex-col items-center gap-4">
        <div className="w-8 h-8 border-2 border-white/30 border-t-white rounded-full animate-spin"></div>
        <p className="text-white/70 text-sm font-mono">Loading Globe...</p>
      </div>
    </div>
  )
})

export default function Home() {
  const [useReactGlobe] = useState(true)
  const [isMobile, setIsMobile] = useState(false)
  const [isChatOpen, setIsChatOpen] = useState(false)
  const chatbotRef = useRef<{ handleFlightSearch: (locations: City[]) => void }>(null)
  const [touchStart, setTouchStart] = useState(0)
  const [touchEnd, setTouchEnd] = useState(0)

  // Detect mobile device
  useEffect(() => {
    const checkMobile = () => {
      setIsMobile(window.innerWidth < 768)
    }
    checkMobile()
    window.addEventListener('resize', checkMobile)
    return () => window.removeEventListener('resize', checkMobile)
  }, [])

  // Prevent body scroll when modal is open on mobile
  useEffect(() => {
    if (isMobile && isChatOpen) {
      document.body.style.overflow = 'hidden'
    } else {
      document.body.style.overflow = 'unset'
    }
    return () => {
      document.body.style.overflow = 'unset'
    }
  }, [isMobile, isChatOpen])

  // Handle swipe down to close
  const handleTouchStart = (e: React.TouchEvent) => {
    setTouchStart(e.targetTouches[0].clientY)
  }

  const handleTouchMove = (e: React.TouchEvent) => {
    setTouchEnd(e.targetTouches[0].clientY)
  }

  const handleTouchEnd = () => {
    if (touchStart - touchEnd < -50) {
      // Swiped down more than 50px
      setIsChatOpen(false)
    }
  }

  const handleFlightSearchFromGlobe = async (locations: City[]) => {
    // Open chat modal on mobile when flight search is triggered
    if (isMobile) {
      setIsChatOpen(true)
    }
    
    if (chatbotRef.current) {
      chatbotRef.current.handleFlightSearch(locations)
    }
  }

  return (
    <main className="h-screen bg-black flex flex-col md:flex-row overflow-hidden">
      {/* Globe Section - Full screen on mobile, 3/5 on desktop */}
      <div className="w-full md:w-3/5 h-full md:h-full flex justify-center items-center relative bg-gradient-to-br from-black via-gray-900 to-black">
        <div className="absolute inset-0 opacity-20">
          <div className="absolute top-[10%] left-[15%] w-1 h-1 bg-white rounded-full animate-pulse"></div>
          <div
            className="absolute top-[25%] right-[20%] w-0.5 h-0.5 bg-white rounded-full animate-pulse"
            style={{ animationDelay: "1s" }}
          ></div>
          <div
            className="absolute top-[60%] left-[10%] w-0.5 h-0.5 bg-white rounded-full animate-pulse"
            style={{ animationDelay: "2s" }}
          ></div>
          <div
            className="absolute top-[80%] right-[30%] w-1 h-1 bg-white rounded-full animate-pulse"
            style={{ animationDelay: "0.5s" }}
          ></div>
          <div
            className="absolute top-[40%] right-[10%] w-0.5 h-0.5 bg-white rounded-full animate-pulse"
            style={{ animationDelay: "1.5s" }}
          ></div>
          <div
            className="absolute top-[15%] left-[40%] w-0.5 h-0.5 bg-white rounded-full animate-pulse"
            style={{ animationDelay: "3s" }}
          ></div>
        </div>
        
        {/* Globe Components */}
        {useReactGlobe ? (
          <ReactGlobeEarth 
            className="w-full h-full" 
            onFlightSearch={handleFlightSearchFromGlobe}
          />
        ) : (
          <div className="flex items-center justify-center w-full h-full">
            <RotatingEarth width={600} height={450} />
          </div>
        )}

        {/* Floating Chat Button - Mobile Only - Pill style at bottom center */}
        {isMobile && (
          <Button
            onClick={() => setIsChatOpen(true)}
            className="fixed bottom-6 left-1/2 -translate-x-1/2 z-40 px-6 py-3 h-12 rounded-full bg-blue-600 hover:bg-blue-700 text-white shadow-2xl border-2 border-white/20 transition-all duration-300 hover:scale-105 flex items-center justify-center gap-2"
          >
            <MessageSquare className="w-5 h-5" />
            <span className="font-medium">Chat</span>
            {/* Pulse animation when chat is closed */}
            {!isChatOpen && (
              <span className="absolute -top-1 -right-1 flex h-4 w-4">
                <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-blue-400 opacity-75"></span>
                <span className="relative inline-flex rounded-full h-4 w-4 bg-blue-500 border-2 border-white"></span>
              </span>
            )}
          </Button>
        )}
      </div>

      {/* Chat Section - Modal on mobile, sidebar on desktop */}
      {isMobile ? (
        <>
          {/* Mobile Modal Overlay */}
          {isChatOpen && (
            <div 
              className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 transition-opacity duration-300"
              onClick={() => setIsChatOpen(false)}
            />
          )}
          
          {/* Mobile Modal Chat */}
          <div 
            className={`fixed inset-x-0 bottom-0 z-50 transition-transform duration-300 ease-out ${
              isChatOpen ? 'translate-y-0' : 'translate-y-full'
            }`}
            style={{ height: '85vh', maxHeight: '85vh' }}
            onTouchStart={handleTouchStart}
            onTouchMove={handleTouchMove}
            onTouchEnd={handleTouchEnd}
          >
            <div className="relative h-full bg-gradient-to-b from-black via-gray-900 to-black rounded-t-3xl shadow-2xl border-t-2 border-white/10">
              {/* Close Button */}
              <Button
                onClick={() => setIsChatOpen(false)}
                className="absolute top-4 right-4 z-10 w-10 h-10 rounded-full bg-white/10 hover:bg-white/20 text-white border border-white/20"
              >
                <X className="w-5 h-5" />
              </Button>
              
              {/* Drag Handle */}
              <div 
                className="absolute top-2 left-1/2 -translate-x-1/2 w-12 h-1.5 bg-white/30 rounded-full cursor-pointer"
                onClick={() => setIsChatOpen(false)}
              />
              
              <ChatbotSection ref={chatbotRef} />
            </div>
          </div>
        </>
      ) : (
        /* Desktop Sidebar */
        <div className="w-2/5 h-full flex flex-col">
          <ChatbotSection ref={chatbotRef} />
        </div>
      )}
    </main>
  )
}
