import React from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { Toaster } from "sonner";

import { AuthProvider } from "@/context/AuthContext";
import { CartProvider } from "@/context/CartContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { Header } from "@/components/Header";
import { Footer } from "@/components/Footer";
import { ProtectedRoute } from "@/components/ProtectedRoute";
import { AdminRoute } from "@/components/AdminRoute";

import HomePage from "@/pages/HomePage";
import ShopPage from "@/pages/ShopPage";
import ProductDetailsPage from "@/pages/ProductDetailsPage";
import CartPage from "@/pages/CartPage";
import CheckoutSuccessPage from "@/pages/CheckoutSuccessPage";
import WishlistPage from "@/pages/WishlistPage";
import TryOnPage from "@/pages/TryOnPage";
import AssistantPage from "@/pages/AssistantPage";
import GamePage from "@/pages/GamePage";
import ProfilePage from "@/pages/ProfilePage";
import LoginPage from "@/pages/LoginPage";
import RegisterPage from "@/pages/RegisterPage";
import AdminDashboard from "@/pages/AdminDashboard";
import AdminProducts from "@/pages/AdminProducts";
import AdminOrders from "@/pages/AdminOrders";
import AdminUsers from "@/pages/AdminUsers";

function App() {
    return (
        <div className="App font-body">
            <BrowserRouter>
                <ThemeProvider>
                    <AuthProvider>
                        <CartProvider>
                            <Header />
                            <main>
                                <Routes>
                                    <Route path="/" element={<HomePage />} />
                                    <Route path="/shop" element={<ShopPage />} />
                                    <Route path="/product/:id" element={<ProductDetailsPage />} />
                                    <Route path="/login" element={<LoginPage />} />
                                    <Route path="/register" element={<RegisterPage />} />
                                    <Route path="/cart" element={<ProtectedRoute><CartPage /></ProtectedRoute>} />
                                    <Route path="/checkout/success" element={<ProtectedRoute><CheckoutSuccessPage /></ProtectedRoute>} />
                                    <Route path="/wishlist" element={<ProtectedRoute><WishlistPage /></ProtectedRoute>} />
                                    <Route path="/tryon" element={<ProtectedRoute><TryOnPage /></ProtectedRoute>} />
                                    <Route path="/assistant" element={<ProtectedRoute><AssistantPage /></ProtectedRoute>} />
                                    <Route path="/game" element={<ProtectedRoute><GamePage /></ProtectedRoute>} />
                                    <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
                                    <Route path="/admin" element={<AdminRoute><AdminDashboard /></AdminRoute>} />
                                    <Route path="/admin/products" element={<AdminRoute><AdminProducts /></AdminRoute>} />
                                    <Route path="/admin/orders" element={<AdminRoute><AdminOrders /></AdminRoute>} />
                                    <Route path="/admin/users" element={<AdminRoute><AdminUsers /></AdminRoute>} />
                                </Routes>
                            </main>
                            <Footer />
                            <Toaster position="bottom-right" toastOptions={{ style: { fontFamily: "Outfit, sans-serif", borderRadius: 0 } }} />
                        </CartProvider>
                    </AuthProvider>
                </ThemeProvider>
            </BrowserRouter>
        </div>
    );
}

export default App;
