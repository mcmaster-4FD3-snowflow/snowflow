from supabase import create_client

supabase = create_client(
    "https://jjqwfbnurilpmqwjztwc.supabase.co",
    "sb_publishable_DTvFvWCWeHViYPUwKytLLA_Hd_anpDz"
)

email = "driver1@test.com"
password = "123456"

result = supabase.auth.sign_in_with_password({
    "email": email,
    "password": password,
})

print("\nAccess token:")
print(result.session.access_token)